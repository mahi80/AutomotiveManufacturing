#!/usr/bin/env bash
# Move the quality-investigation site (VERITAS, /twin, the investigation app) from Render to AWS.
#
# Target: Amazon ECS Express Mode (Fargate + managed HTTPS load balancer + URL), image in ECR,
# secrets in SSM Parameter Store, Postgres on RDS. App Runner is not used: AWS closed it to new
# customers on 30 April 2026 and points to ECS Express Mode instead.
#
# Run the steps in order from the repository root. Each step is safe to run again.
#   deploy/aws/migrate.sh check      # tools, account, region; creates nothing
#   deploy/aws/migrate.sh roles      # IAM roles for ECS Express Mode (free)
#   deploy/aws/migrate.sh image      # build the Docker image and push it to ECR
#   deploy/aws/migrate.sh secrets    # copy deploy/aws/.env.aws into SSM Parameter Store
#   deploy/aws/migrate.sh db         # create the RDS Postgres database          (costs money)
#   deploy/aws/migrate.sh dbcopy     # copy the Render Postgres data into RDS
#   deploy/aws/migrate.sh service    # create the ECS Express service and print its URL (costs money)
#   deploy/aws/migrate.sh deploy     # rebuild, push and roll out a new version
#   deploy/aws/migrate.sh status     # service state and URL
#   deploy/aws/migrate.sh destroy    # delete the service and the database (asks first)
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
[ -f "$HERE/config.env" ] && . "$HERE/config.env"

REGION="${AWS_REGION:-ap-south-1}"
APP="${APP_NAME:-quality-investigation}"
PARAM_PREFIX="${PARAM_PREFIX:-/$APP}"
CPU="${TASK_CPU:-1024}"            # 1 vCPU
MEM="${TASK_MEMORY:-2048}"         # 2 GB (the twin simulator and Ask your company hold data in memory)
MIN_TASKS="${MIN_TASKS:-1}"
MAX_TASKS="${MAX_TASKS:-2}"
DB_CLASS="${DB_CLASS:-db.t4g.micro}"
DB_NAME="${DB_NAME:-qinv}"
DB_USER="${DB_USER:-qinv}"
PORT=10000

aws() { command aws --region "$REGION" "$@"; }
say() { printf '\n== %s\n' "$*"; }
acct() { aws sts get-caller-identity --query Account --output text; }
repo_uri() { echo "$(acct).dkr.ecr.$REGION.amazonaws.com/$APP"; }
svc_arn() { aws ecs list-services --query "serviceArns[?contains(@, '/$APP')]|[0]" --output text 2>/dev/null | grep -v None || true; }

check() {
  say "Tools"
  for t in aws docker jq; do command -v "$t" >/dev/null || { echo "missing: $t"; exit 1; }; echo "ok: $t"; done
  command -v pg_dump >/dev/null && echo "ok: pg_dump (for dbcopy)" || echo "note: pg_dump not found; needed only for dbcopy"
  say "Account"
  aws sts get-caller-identity --output table
  echo "Region: $REGION   App: $APP   Image: $(repo_uri):latest"
  aws ecs create-express-gateway-service help >/dev/null 2>&1 || { echo "Your AWS CLI is too old for ECS Express Mode. Update AWS CLI v2."; exit 1; }
  echo "ECS Express Mode: available in this CLI"
}

roles() {
  say "IAM roles"
  aws iam get-role --role-name ecsTaskExecutionRole >/dev/null 2>&1 || aws iam create-role --role-name ecsTaskExecutionRole \
    --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ecs-tasks.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
  aws iam attach-role-policy --role-name ecsTaskExecutionRole --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy
  aws iam put-role-policy --role-name ecsTaskExecutionRole --policy-name "$APP-read-params" --policy-document "$(jq -nc \
    --arg r "arn:aws:ssm:$REGION:$(acct):parameter$PARAM_PREFIX/*" \
    '{Version:"2012-10-17",Statement:[{Effect:"Allow",Action:["ssm:GetParameters","ssm:GetParameter"],Resource:$r}]}')"
  aws iam get-role --role-name ecsInfrastructureRoleForExpressServices >/dev/null 2>&1 || aws iam create-role --role-name ecsInfrastructureRoleForExpressServices \
    --assume-role-policy-document '{"Version":"2012-10-17","Statement":[{"Sid":"AllowAccessInfrastructureForECSExpressServices","Effect":"Allow","Principal":{"Service":"ecs.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
  aws iam attach-role-policy --role-name ecsInfrastructureRoleForExpressServices --policy-arn arn:aws:iam::aws:policy/service-role/AmazonECSInfrastructureRoleforExpressGatewayServices
  echo "Roles ready. New roles can take about a minute before ECS can use them."
}

image() {
  say "Image"
  aws ecr describe-repositories --repository-names "$APP" >/dev/null 2>&1 || aws ecr create-repository --repository-name "$APP" --image-scanning-configuration scanOnPush=true >/dev/null
  aws ecr get-login-password | docker login --username AWS --password-stdin "$(acct).dkr.ecr.$REGION.amazonaws.com"
  local tag; tag="$(git -C "$ROOT" rev-parse --short HEAD)"
  docker build --platform linux/amd64 -f "$ROOT/investigation/Dockerfile" -t "$(repo_uri):$tag" -t "$(repo_uri):latest" "$ROOT"
  docker push "$(repo_uri):$tag"; docker push "$(repo_uri):latest"
  echo "$tag" > "$HERE/.last_tag"
  echo "Pushed $(repo_uri):$tag"
}

secrets() {
  say "Secrets"
  local f="$HERE/.env.aws"
  [ -f "$f" ] || { echo "Create $f first: cp deploy/aws/env.aws.example deploy/aws/.env.aws, then fill it in."; exit 1; }
  local n=0
  while IFS= read -r line || [ -n "$line" ]; do
    [[ -z "$line" || "$line" =~ ^[[:space:]]*# ]] && continue
    local k="${line%%=*}" v="${line#*=}"
    [ -z "$v" ] && { echo "skip (empty): $k"; continue; }
    aws ssm put-parameter --name "$PARAM_PREFIX/$k" --type SecureString --value "$v" --overwrite >/dev/null
    echo "saved: $k"; n=$((n+1))
  done < "$f"
  echo "$n parameters under $PARAM_PREFIX/ (values never printed)"
}

container_json() {
  local img="$1" acc; acc="$(acct)"
  local names; names="$(aws ssm get-parameters-by-path --path "$PARAM_PREFIX" --query 'Parameters[].Name' --output text | tr '\t' '\n' | sed '/^$/d')"
  jq -nc --arg img "$img" --argjson port "$PORT" --arg app "$APP" --arg names "$names" --arg base "arn:aws:ssm:$REGION:$acc:parameter" '
    {image:$img, containerPort:$port,
     awsLogsConfiguration:{logGroup:("/ecs/" + $app), logStreamPrefix:"web"},
     environment:[{name:"PORT",value:($port|tostring)}],
     secrets:[ $names | split("\n")[] | select(length>0) | {name:(split("/")|last), valueFrom:($base + .)} ]}'
}

service() {
  say "Service"
  [ -n "$(svc_arn)" ] && { echo "Service exists. Use: deploy/aws/migrate.sh deploy"; status; return; }
  aws logs create-log-group --log-group-name "/ecs/$APP" 2>/dev/null || true
  local acc; acc="$(acct)"
  aws ecs create-express-gateway-service \
    --service-name "$APP" \
    --execution-role-arn "arn:aws:iam::$acc:role/ecsTaskExecutionRole" \
    --infrastructure-role-arn "arn:aws:iam::$acc:role/ecsInfrastructureRoleForExpressServices" \
    --primary-container "$(container_json "$(repo_uri):latest")" \
    --cpu "$CPU" --memory "$MEM" --cpu-architecture X86_64 \
    --health-check-path /healthz \
    --scaling-target "{\"minTaskCount\":$MIN_TASKS,\"maxTaskCount\":$MAX_TASKS}" \
    --monitor-resources
  status
}

deploy() {
  image
  local arn; arn="$(svc_arn)"; [ -n "$arn" ] || { echo "No service yet. Run: deploy/aws/migrate.sh service"; exit 1; }
  say "Rolling out $(cat "$HERE/.last_tag")"
  aws ecs update-express-gateway-service --service-arn "$arn" \
    --primary-container "$(container_json "$(repo_uri):$(cat "$HERE/.last_tag")")" --monitor-resources
}

status() {
  local arn; arn="$(svc_arn)"; [ -n "$arn" ] || { echo "No service yet."; return; }
  aws ecs describe-express-gateway-service --service-arn "$arn" --output json | jq '{status:.service.status, updated:.service.updatedAt, deployment:.service.currentDeployment}'
  echo "URL: https://$APP.ecs.$REGION.on.aws/   (the exact URL is in the ECS console if this differs)"
}

db() {
  say "RDS Postgres ($DB_CLASS)"
  if aws rds describe-db-instances --db-instance-identifier "$APP-db" >/dev/null 2>&1; then echo "Database exists."; else
    local vpc cidr sg myip pw
    vpc="$(aws ec2 describe-vpcs --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text)"
    cidr="$(aws ec2 describe-vpcs --vpc-ids "$vpc" --query 'Vpcs[0].CidrBlock' --output text)"
    sg="$(aws ec2 create-security-group --group-name "$APP-db" --description "$APP Postgres" --vpc-id "$vpc" --query GroupId --output text)"
    aws ec2 authorize-security-group-ingress --group-id "$sg" --protocol tcp --port 5432 --cidr "$cidr" >/dev/null
    myip="$(curl -s https://checkip.amazonaws.com)"
    aws ec2 authorize-security-group-ingress --group-id "$sg" --protocol tcp --port 5432 --cidr "$myip/32" >/dev/null   # for dbcopy; removed by: migrate.sh dbclose
    pw="$(openssl rand -hex 24)"
    aws rds create-db-instance --db-instance-identifier "$APP-db" --engine postgres --db-instance-class "$DB_CLASS" \
      --allocated-storage 20 --storage-type gp3 --db-name "$DB_NAME" --master-username "$DB_USER" --master-user-password "$pw" \
      --vpc-security-group-ids "$sg" --publicly-accessible --backup-retention-period 7 --storage-encrypted --no-multi-az >/dev/null
    echo "Waiting for the database (about 5-10 minutes)…"
    aws rds wait db-instance-available --db-instance-identifier "$APP-db"
    local host; host="$(aws rds describe-db-instances --db-instance-identifier "$APP-db" --query 'DBInstances[0].Endpoint.Address' --output text)"
    aws ssm put-parameter --name "$PARAM_PREFIX/PLANT_DB_URL" --type SecureString --overwrite \
      --value "postgresql://$DB_USER:$pw@$host:5432/$DB_NAME?sslmode=require" >/dev/null
    echo "Database ready. Its URL is saved as $PARAM_PREFIX/PLANT_DB_URL (the app reads it; password never printed)."
  fi
}

dbcopy() {
  say "Copy Render Postgres → RDS"
  [ -n "${OLD_DB_URL:-}" ] || { echo "Set OLD_DB_URL to the Render database's External URL (Render dashboard → database → Connect), e.g.  OLD_DB_URL='postgres://…' deploy/aws/migrate.sh dbcopy"; exit 1; }
  local new; new="$(aws ssm get-parameter --name "$PARAM_PREFIX/PLANT_DB_URL" --with-decryption --query Parameter.Value --output text)"
  pg_dump --no-owner --no-acl --format=custom "$OLD_DB_URL" -f /tmp/$APP.dump
  pg_restore --no-owner --no-acl --clean --if-exists -d "$new" /tmp/$APP.dump || echo "pg_restore reported warnings (often harmless on a fresh database); check the tables below."
  psql "$new" -c "select table_name from information_schema.tables where table_schema='public' order by 1" | head -40
  rm -f /tmp/$APP.dump
}

dbclose() {
  local sg; sg="$(aws ec2 describe-security-groups --filters Name=group-name,Values="$APP-db" --query 'SecurityGroups[0].GroupId' --output text)"
  local myip; myip="$(curl -s https://checkip.amazonaws.com)"
  aws ec2 revoke-security-group-ingress --group-id "$sg" --protocol tcp --port 5432 --cidr "$myip/32" && echo "Closed database access from $myip."
}

destroy() {
  read -r -p "Delete the ECS service AND the RDS database $APP-db (a final snapshot is kept)? Type the app name to confirm: " a
  [ "$a" = "$APP" ] || { echo "Cancelled."; exit 1; }
  local arn; arn="$(svc_arn)"; [ -n "$arn" ] && aws ecs delete-express-gateway-service --service-arn "$arn" >/dev/null && echo "Service deleted."
  aws rds delete-db-instance --db-instance-identifier "$APP-db" --final-db-snapshot-identifier "$APP-final-$(date +%Y%m%d%H%M)" >/dev/null 2>&1 && echo "Database deleting (final snapshot kept)." || true
  echo "ECR images and SSM parameters are kept; delete them in the console if no longer needed."
}

cmd="${1:-help}"
case "$cmd" in
  check|roles|image|secrets|db|dbcopy|dbclose|service|deploy|status|destroy) "$cmd" ;;
  *) sed -n '2,20p' "$0" ;;
esac
