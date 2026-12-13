from aws_cdk import (
    CfnOutput,
    RemovalPolicy,
    Stack,
    aws_iam as iam,
    aws_s3 as s3,
)
from constructs import Construct

# Prefix keeps the CDK resources separate from the console, cfn- and tf- versions
PREFIX = "cdk"

# user name -> group name (same 10 users as the brief)
USERS = {
    "Dev-1": "Developers",
    "Dev-2": "Developers",
    "Dev-3": "Developers",
    "Dev-4": "Developers",
    "Ops-1": "Operations",
    "Ops-2": "Operations",
    "Finance-1": "Finance",
    "Analyst-1": "Analysts",
    "Analyst-2": "Analysts",
    "Analyst-3": "Analysts",
}

# Actions the S3 console needs to list buckets (from the AWS IAM example
# "read and write access to objects in an S3 bucket, programmatically and in the console")
S3_CONSOLE_ACTIONS = [
    "s3:GetAccountPublicAccessBlock",
    "s3:GetBucketAcl",
    "s3:GetBucketLocation",
    "s3:GetBucketPolicyStatus",
    "s3:GetBucketPublicAccessBlock",
    "s3:ListAccessPoints",
    "s3:ListAllMyBuckets",
]

# NOTE: plain strings, NOT f-strings. "${aws:username}" is an IAM policy
# variable and must reach AWS exactly as written.
OWN_USER_ARN = "arn:aws:iam::*:user/${aws:username}"


class Project1CdkStack(Stack):

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # ---------- S3 buckets ----------
        # DESTROY so `cdk destroy` removes them (the default is to orphan/keep the bucket).
        # Buckets must be empty for this to work; auto_delete_objects is not used because
        # it adds a custom resource (Lambda) we don't need for this project.
        app_assets = s3.Bucket(
            self,
            "AppAssetsBucket",
            bucket_name=f"{PREFIX}-startupco-app-assets-{self.account}",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            removal_policy=RemovalPolicy.DESTROY,
        )

        user_data = s3.Bucket(
            self,
            "UserDataBucket",
            bucket_name=f"{PREFIX}-startupco-user-data-{self.account}",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            removal_policy=RemovalPolicy.DESTROY,
        )

        # ---------- Enforce-MFA policy (same 5 statements as the other versions) ----------
        enforce_mfa = iam.ManagedPolicy(
            self,
            "EnforceMfaPolicy",
            managed_policy_name=f"{PREFIX}-Enforce-MFA",
            statements=[
                iam.PolicyStatement(
                    sid="AllowViewAccountInfo",
                    actions=[
                        "iam:GetAccountPasswordPolicy",
                        "iam:ListVirtualMFADevices",
                    ],
                    resources=["*"],
                ),
                iam.PolicyStatement(
                    sid="AllowManageOwnPasswords",
                    actions=[
                        "iam:ChangePassword",
                        "iam:GetUser",
                    ],
                    resources=[OWN_USER_ARN],
                ),
                iam.PolicyStatement(
                    sid="AllowManageOwnVirtualMFADevice",
                    actions=["iam:CreateVirtualMFADevice"],
                    resources=["arn:aws:iam::*:mfa/*"],
                ),
                iam.PolicyStatement(
                    sid="AllowManageOwnUserMFA",
                    actions=[
                        "iam:DeactivateMFADevice",
                        "iam:EnableMFADevice",
                        "iam:GetUser",
                        "iam:GetMFADevice",
                        "iam:ListMFADevices",
                        "iam:ResyncMFADevice",
                    ],
                    resources=[OWN_USER_ARN],
                ),
                iam.PolicyStatement(
                    sid="DenyAllExceptListedIfNoMFA",
                    effect=iam.Effect.DENY,
                    not_actions=[
                        "iam:CreateVirtualMFADevice",
                        "iam:EnableMFADevice",
                        "iam:GetUser",
                        "iam:ListMFADevices",
                        "iam:ListVirtualMFADevices",
                        "iam:ResyncMFADevice",
                        "sts:GetSessionToken",
                        "iam:ChangePassword",
                        "iam:GetAccountPasswordPolicy",
                    ],
                    resources=["*"],
                    conditions={
                        "BoolIfExists": {"aws:MultiFactorAuthPresent": "false"}
                    },
                ),
            ],
        )

        # ---------- Custom S3 policies ----------
        developers_s3 = iam.ManagedPolicy(
            self,
            "DevelopersS3AppAssetsPolicy",
            managed_policy_name=f"{PREFIX}-Developers-S3-AppAssets",
            statements=[
                iam.PolicyStatement(
                    sid="S3ConsoleAccess",
                    actions=S3_CONSOLE_ACTIONS,
                    resources=["*"],
                ),
                iam.PolicyStatement(
                    sid="ListObjectsInBucket",
                    actions=["s3:ListBucket"],
                    resources=[app_assets.bucket_arn],
                ),
                iam.PolicyStatement(
                    sid="AllObjectActions",
                    actions=["s3:*Object"],
                    resources=[app_assets.arn_for_objects("*")],
                ),
            ],
        )

        analysts_s3 = iam.ManagedPolicy(
            self,
            "AnalystsS3UserDataReadOnlyPolicy",
            managed_policy_name=f"{PREFIX}-Analysts-S3-UserData-ReadOnly",
            statements=[
                iam.PolicyStatement(
                    sid="S3ConsoleAccess",
                    actions=S3_CONSOLE_ACTIONS,
                    resources=["*"],
                ),
                iam.PolicyStatement(
                    sid="ListObjectsInBucket",
                    actions=["s3:ListBucket"],
                    resources=[user_data.bucket_arn],
                ),
                iam.PolicyStatement(
                    sid="ReadObjectsOnly",
                    actions=["s3:GetObject"],
                    resources=[user_data.arn_for_objects("*")],
                ),
            ],
        )

        # ---------- Groups and their policies ----------
        aws_managed = iam.ManagedPolicy.from_aws_managed_policy_name

        group_policies = {
            "Developers": [
                aws_managed("AmazonEC2FullAccess"),
                aws_managed("CloudWatchLogsReadOnlyAccess"),
                developers_s3,
                enforce_mfa,
            ],
            "Operations": [
                aws_managed("AmazonEC2FullAccess"),
                aws_managed("CloudWatchFullAccessV2"),
                aws_managed("AmazonSSMFullAccess"),
                aws_managed("AmazonRDSFullAccess"),
                enforce_mfa,
            ],
            "Finance": [
                aws_managed("job-function/Billing"),
                aws_managed("job-function/ViewOnlyAccess"),
                enforce_mfa,
            ],
            "Analysts": [
                aws_managed("AmazonRDSReadOnlyAccess"),
                analysts_s3,
                enforce_mfa,
            ],
        }

        groups = {}
        for group_name, policies in group_policies.items():
            groups[group_name] = iam.Group(
                self,
                f"{group_name}Group",
                group_name=f"{PREFIX}-{group_name}",
                managed_policies=policies,
            )

        # ---------- Users ----------
        # No password: console passwords are set manually so none are stored in code.
        for user_name, group_name in USERS.items():
            iam.User(
                self,
                f"{user_name.replace('-', '')}User",
                user_name=f"{PREFIX}-{user_name}",
                groups=[groups[group_name]],
            )

        # ---------- Outputs ----------
        CfnOutput(self, "AppAssetsBucketName", value=app_assets.bucket_name)
        CfnOutput(self, "UserDataBucketName", value=user_data.bucket_name)
        CfnOutput(
            self,
            "GroupNames",
            value=", ".join(f"{PREFIX}-{name}" for name in group_policies),
        )
