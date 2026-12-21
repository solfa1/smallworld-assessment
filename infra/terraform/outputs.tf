output "redis_endpoint" {
  value = aws_elasticache_replication_group.redis.primary_endpoint_address
}

output "secret_arn" {
  value = aws_secretsmanager_secret.django.arn
}

output "app_role_arn" {
  value = aws_iam_role.app.arn
}