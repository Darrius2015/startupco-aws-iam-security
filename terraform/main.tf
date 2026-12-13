# Account ID is used to make the S3 bucket names globally unique.
data "aws_caller_identity" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id

  groups = toset(["Developers", "Operations", "Finance", "Analysts"])

  # Permissions for each group: AWS managed policy ARNs plus our own custom policies.
  group_policies = {
    Developers = [
      aws_iam_policy.enforce_mfa.arn,
      "arn:aws:iam::aws:policy/AmazonEC2FullAccess",
      "arn:aws:iam::aws:policy/CloudWatchLogsReadOnlyAccess",
      aws_iam_policy.developers_s3_app_assets.arn,
    ]
    Operations = [
      aws_iam_policy.enforce_mfa.arn,
      "arn:aws:iam::aws:policy/AmazonEC2FullAccess",
      "arn:aws:iam::aws:policy/CloudWatchFullAccessV2",
      "arn:aws:iam::aws:policy/AmazonSSMFullAccess",
      "arn:aws:iam::aws:policy/AmazonRDSFullAccess",
    ]
    Finance = [
      aws_iam_policy.enforce_mfa.arn,
      "arn:aws:iam::aws:policy/job-function/Billing",
      "arn:aws:iam::aws:policy/job-function/ViewOnlyAccess",
    ]
    Analysts = [
      aws_iam_policy.enforce_mfa.arn,
      "arn:aws:iam::aws:policy/AmazonRDSReadOnlyAccess",
      aws_iam_policy.analysts_s3_user_data_read_only.arn,
    ]
  }

  # Flatten into one entry per group/policy pair, e.g. "Developers-0".
  group_policy_attachments = merge([
    for group, arns in local.group_policies : {
      for i, arn in arns : "${group}-${i}" => { group = group, policy_arn = arn }
    }
  ]...)

  # S3 console permissions shared by both S3 policies (from the AWS IAM User Guide example).
  s3_console_actions = [
    "s3:GetAccountPublicAccessBlock",
    "s3:GetBucketAcl",
    "s3:GetBucketLocation",
    "s3:GetBucketPolicyStatus",
    "s3:GetBucketPublicAccessBlock",
    "s3:ListAccessPoints",
    "s3:ListAllMyBuckets",
  ]
}

# -----------------------------------------------------------------------------
# Account password policy (account-wide - there is only one per account)
# -----------------------------------------------------------------------------
resource "aws_iam_account_password_policy" "this" {
  minimum_password_length        = 12
  require_uppercase_characters   = true
  require_lowercase_characters   = true
  require_numbers                = true
  require_symbols                = true
  allow_users_to_change_password = true
  password_reuse_prevention      = 5
  hard_expiry                    = false
  # max_password_age left unset = passwords never expire (NCSC guidance)
}

# -----------------------------------------------------------------------------
# S3 buckets
# -----------------------------------------------------------------------------
resource "aws_s3_bucket" "app_assets" {
  bucket = "${var.prefix}-startupco-app-assets-${local.account_id}"
}

resource "aws_s3_bucket_public_access_block" "app_assets" {
  bucket                  = aws_s3_bucket.app_assets.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket" "user_data" {
  bucket = "${var.prefix}-startupco-user-data-${local.account_id}"
}

resource "aws_s3_bucket_public_access_block" "user_data" {
  bucket                  = aws_s3_bucket.user_data.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# -----------------------------------------------------------------------------
# Customer managed policies
# NOTE: "$${aws:username}" is Terraform's escape for the literal IAM policy
# variable ${aws:username}. Without the extra $ Terraform would try to
# interpolate it and fail.
# -----------------------------------------------------------------------------
resource "aws_iam_policy" "enforce_mfa" {
  name        = "${var.prefix}-Enforce-MFA"
  description = "Denies all actions except password and MFA self-management until the user signs in with MFA."

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "AllowViewAccountInfo"
        Effect   = "Allow"
        Action   = ["iam:GetAccountPasswordPolicy", "iam:ListVirtualMFADevices"]
        Resource = "*"
      },
      {
        Sid      = "AllowManageOwnPasswords"
        Effect   = "Allow"
        Action   = ["iam:ChangePassword", "iam:GetUser"]
        Resource = "arn:aws:iam::*:user/$${aws:username}"
      },
      {
        Sid      = "AllowManageOwnVirtualMFADevice"
        Effect   = "Allow"
        Action   = ["iam:CreateVirtualMFADevice"]
        Resource = "arn:aws:iam::*:mfa/*"
      },
      {
        Sid    = "AllowManageOwnUserMFA"
        Effect = "Allow"
        Action = [
          "iam:DeactivateMFADevice",
          "iam:EnableMFADevice",
          "iam:GetUser",
          "iam:GetMFADevice",
          "iam:ListMFADevices",
          "iam:ResyncMFADevice",
        ]
        Resource = "arn:aws:iam::*:user/$${aws:username}"
      },
      {
        Sid    = "DenyAllExceptListedIfNoMFA"
        Effect = "Deny"
        NotAction = [
          "iam:CreateVirtualMFADevice",
          "iam:EnableMFADevice",
          "iam:GetUser",
          "iam:ListMFADevices",
          "iam:ListVirtualMFADevices",
          "iam:ResyncMFADevice",
          "sts:GetSessionToken",
          "iam:ChangePassword",
          "iam:GetAccountPasswordPolicy",
        ]
        Resource = "*"
        Condition = {
          BoolIfExists = { "aws:MultiFactorAuthPresent" = "false" }
        }
      },
    ]
  })
}

resource "aws_iam_policy" "developers_s3_app_assets" {
  name        = "${var.prefix}-Developers-S3-AppAssets"
  description = "Read and write access to objects in the application assets bucket only."

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "S3ConsoleAccess"
        Effect   = "Allow"
        Action   = local.s3_console_actions
        Resource = "*"
      },
      {
        Sid      = "ListObjectsInBucket"
        Effect   = "Allow"
        Action   = "s3:ListBucket"
        Resource = aws_s3_bucket.app_assets.arn
      },
      {
        Sid      = "AllObjectActions"
        Effect   = "Allow"
        Action   = "s3:*Object"
        Resource = "${aws_s3_bucket.app_assets.arn}/*"
      },
    ]
  })
}

resource "aws_iam_policy" "analysts_s3_user_data_read_only" {
  name        = "${var.prefix}-Analysts-S3-UserData-ReadOnly"
  description = "Read-only access to objects in the user data bucket."

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "S3ConsoleAccess"
        Effect   = "Allow"
        Action   = local.s3_console_actions
        Resource = "*"
      },
      {
        Sid      = "ListObjectsInBucket"
        Effect   = "Allow"
        Action   = "s3:ListBucket"
        Resource = aws_s3_bucket.user_data.arn
      },
      {
        Sid      = "ReadObjectsOnly"
        Effect   = "Allow"
        Action   = "s3:GetObject"
        Resource = "${aws_s3_bucket.user_data.arn}/*"
      },
    ]
  })
}

# -----------------------------------------------------------------------------
# IAM groups and their policy attachments
# -----------------------------------------------------------------------------
resource "aws_iam_group" "this" {
  for_each = local.groups
  name     = "${var.prefix}-${each.key}"
}

resource "aws_iam_group_policy_attachment" "this" {
  for_each   = local.group_policy_attachments
  group      = aws_iam_group.this[each.value.group].name
  policy_arn = each.value.policy_arn
}

# -----------------------------------------------------------------------------
# IAM users and group membership
# force_destroy lets "terraform destroy" remove a user even if a console
# password or MFA device was added outside Terraform (the issue that blocked
# the CloudFormation stack delete).
# -----------------------------------------------------------------------------
resource "aws_iam_user" "this" {
  for_each      = var.users
  name          = "${var.prefix}-${each.key}"
  force_destroy = true
}

resource "aws_iam_user_group_membership" "this" {
  for_each = var.users
  user     = aws_iam_user.this[each.key].name
  groups   = [aws_iam_group.this[each.value].name]
}
