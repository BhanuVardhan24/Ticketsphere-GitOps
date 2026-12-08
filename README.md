# TicketSphere GitOps

GitOps configuration for the TicketSphere booking platform.

## Architecture

- Amazon EKS
- Argo CD
- Helm
- AWS Application Load Balancer
- PostgreSQL
- Redis
- Amazon SQS
- External Secrets Operator

## Environments

### Staging

Namespace: ticketsphere-staging

- Isolated PostgreSQL
- Isolated Redis
- Staging SQS
- Independent booking services

### Production

Namespace: ticketsphere

- Amazon RDS PostgreSQL
- Amazon ElastiCache Redis
- Production SQS
- AWS Load Balancer Controller

## Deployment workflow

1. Publish the application image through GitHub Actions.
2. Retrieve the immutable ECR digest.
3. Update staging values on a feature branch.
4. Review and merge the staging PR.
5. Verify Argo CD synchronization.
6. Test the staging environment.
7. Promote the verified digest through a production PR.
8. Verify application health and transaction correctness.

Argo CD manages deployment and configuration reconciliation.