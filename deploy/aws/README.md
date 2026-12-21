# Move from Render to AWS

One script, `migrate.sh`, moves the whole site to AWS: the VERITAS site, `/twin`, the investigation app and the Postgres data.

| Piece | Render today | AWS |
|---|---|---|
| App (Docker, `investigation/Dockerfile`) | Free web service | **ECS Express Mode**: Fargate + managed HTTPS load balancer + a `*.on.aws` URL |
| Image | Built by Render | **ECR** repository `quality-investigation` |
| Secrets and settings | Render environment | **SSM Parameter Store**, encrypted, under `/quality-investigation/` |
| Postgres (`PLANT_DB_URL`, leads) | Render Postgres | **RDS Postgres** `db.t4g.micro`, encrypted, 7-day backups |
| Logs | Render logs | CloudWatch `/ecs/quality-investigation` |

App Runner is not used: AWS closed it to new customers on 30 April 2026 and recommends ECS Express Mode.

## Before you start

- AWS CLI v2 (recent; it must have `aws ecs create-express-gateway-service`), Docker, `jq`; `pg_dump`/`psql` for the data copy.
- `aws configure` with a user that can manage IAM, ECR, ECS, RDS, EC2 security groups, SSM and CloudWatch Logs.
- Region defaults to `ap-south-1` (Mumbai). Override in `deploy/aws/config.env` (see `config.env.example`).

## Steps (run from the repository root)

```bash
deploy/aws/migrate.sh check                    # tools, account, region; creates nothing
deploy/aws/migrate.sh roles                    # IAM roles (free)
deploy/aws/migrate.sh image                    # build + push to ECR
cp deploy/aws/env.aws.example deploy/aws/.env.aws   # fill in from Render → Environment (file is git-ignored)
deploy/aws/migrate.sh secrets                  # → SSM Parameter Store
deploy/aws/migrate.sh db                       # RDS Postgres, ~5-10 min; saves PLANT_DB_URL itself
OLD_DB_URL='postgres://…render…' deploy/aws/migrate.sh dbcopy   # Render data → RDS
deploy/aws/migrate.sh dbclose                  # close the temporary database access from your IP
deploy/aws/migrate.sh service                  # create the service; prints status and URL
```

Later releases: `deploy/aws/migrate.sh deploy` (build, push, roll out). State: `deploy/aws/migrate.sh status`.

## Cut-over checklist

1. Open the new URL: `/veritas/`, `/twin/`, `/healthz`, and try Nucleus, Ask SAP and Ask your company.
2. **Google sign-in:** Google Cloud console → Credentials → the OAuth client → add `https://<new-url>/auth` as an authorised redirect URI.
3. **Microsoft sign-in:** Entra ID → App registrations → the app → Authentication → add `https://<new-url>/auth/microsoft` as a redirect URI.
4. Point your domain (if any) at the new service, or update links you have sent out.
5. Only then suspend the Render service (Render → service → Settings → Suspend) and, after a week, delete the Render database.

## Rough monthly cost (ap-south-1, check the AWS pricing pages before you start)

| Item | Approx. |
|---|---|
| Fargate, 1 vCPU / 2 GB, one task always on | $35–40 |
| Load balancer (created by Express Mode) | $18–20 |
| RDS `db.t4g.micro` + 20 GB gp3 | $15–18 |
| ECR, logs, SSM | under $3 |
| **Total** | **about $70–80 / month** |

To cut it: `TASK_CPU=512 TASK_MEMORY=1024` (about half the Fargate cost), or keep an existing Postgres and skip the `db` step.

## Safety

- Secrets never go in git or chat: they go from `.env.aws` (git-ignored) straight into encrypted SSM parameters, and the script never prints values.
- The database is encrypted and reachable only from inside the default VPC once `dbclose` has run.
- `destroy` asks for the app name, deletes the service and the database, and keeps a final database snapshot.
