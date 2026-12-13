output "app_assets_bucket" {
  value = aws_s3_bucket.app_assets.bucket
}

output "user_data_bucket" {
  value = aws_s3_bucket.user_data.bucket
}

output "groups" {
  value = [for g in aws_iam_group.this : g.name]
}

output "users" {
  value = { for k, u in aws_iam_user.this : u.name => "${var.prefix}-${var.users[k]}" }
}
