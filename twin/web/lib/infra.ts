// What the solution needs to run, per cloud, with a first sizing. Sizes are estimates to confirm in the pilot.
export interface InfraRow { layer: string; need: string; azure: string; aws: string; gcp: string; pilot: string; prod: string; why: string }

export const INFRA: InfraRow[] = [
  // Compute
  { layer: "Compute", need: "Web app + API (twin, investigation API)", azure: "Azure Container Apps (Consumption + Dedicated D4 profile)", aws: "Amazon ECS on Fargate", gcp: "Cloud Run",
    pilot: "2 replicas × 1 vCPU, 2 GiB", prod: "3–6 replicas × 2 vCPU, 4 GiB, autoscale on HTTP", why: "Stateless containers; scale to zero out of shift" },
  { layer: "Compute", need: "Agent runtime (LangGraph workers + MCP tool servers)", azure: "Azure Container Apps (apps + jobs)", aws: "Amazon ECS on Fargate (services + scheduled tasks)", gcp: "Cloud Run (services + jobs)",
    pilot: "2 × 2 vCPU, 4 GiB", prod: "4–10 × 2 vCPU, 8 GiB, scale on queue depth", why: "Long investigations run as queued jobs, not in the web request" },
  { layer: "Compute", need: "Edge connector at each plant (Ignition, Kepware, SAP read)", azure: "Azure IoT Edge or Arc-enabled VM", aws: "AWS IoT Greengrass on a plant VM", gcp: "Container on a plant VM → Pub/Sub",
    pilot: "1 VM: 4 vCPU, 8 GiB, 100 GB SSD", prod: "1 VM per plant (5), same size, HA pair at big sites", why: "Outbound only; buffers data if the link drops" },
  // AI
  { layer: "AI models", need: "Reasoning LLM for the investigator", azure: "Azure OpenAI (GPT-4.1 class) or Claude in Azure AI Foundry", aws: "Amazon Bedrock (Claude, Llama)", gcp: "Vertex AI (Gemini, Claude)",
    pilot: "Pay per token, ~2M tokens/day", prod: "~20M tokens/day; provisioned throughput if steady", why: "Runs in your account; prompts and records are not used for training" },
  { layer: "AI models", need: "Embeddings + reranker", azure: "Cohere Embed v4 + Cohere Rerank in Azure AI Foundry", aws: "Cohere Embed + Cohere Rerank on Amazon Bedrock", gcp: "Vertex AI text embeddings + Vertex AI Ranking API",
    pilot: "~1M chunks embedded once; ~5k queries/day", prod: "~5M chunks; ~50k queries/day", why: "Rerank cuts wrong SOP/8D hits before the LLM reads them" },
  { layer: "AI models", need: "Guardrails + content safety", azure: "Azure AI Content Safety (prompt shields)", aws: "Amazon Bedrock Guardrails", gcp: "Model Armor + Vertex AI safety filters",
    pilot: "Per call", prod: "Per call", why: "Blocks prompt injection from documents and PII leaks" },
  // Data
  { layer: "Search & vectors", need: "Vector + keyword search (SOPs, 8Ds, FMEA, manuals)", azure: "Azure AI Search (Standard S1, hybrid + semantic ranker)", aws: "Amazon OpenSearch Serverless (vector) or Bedrock Knowledge Bases", gcp: "Vertex AI Vector Search (or AlloyDB + pgvector)",
    pilot: "1 replica, 1 partition (~1M vectors, 1024-dim)", prod: "3 replicas, 2 partitions for HA", why: "Hybrid search finds part numbers and meaning together" },
  { layer: "Memory", need: "Agent memory, sessions, audit trail", azure: "Azure Cosmos DB for NoSQL (autoscale)", aws: "Amazon DynamoDB (on-demand)", gcp: "Firestore (native mode)",
    pilot: "Autoscale up to 1,000 RU/s, ~20 GB", prod: "Up to 4,000 RU/s, ~200 GB, point-in-time restore", why: "Every agent step and approval kept for audit" },
  { layer: "Plant model", need: "Plant model DB (SAP + MES + lab joined by lot)", azure: "Azure Database for PostgreSQL – Flexible Server", aws: "Amazon RDS for PostgreSQL", gcp: "Cloud SQL for PostgreSQL",
    pilot: "4 vCPU, 16 GiB, 256 GB", prod: "8 vCPU, 32 GiB, 1 TB + HA standby", why: "One schema per plant; read-only for the agent" },
  { layer: "Plant model", need: "Machine history (Ignition tags, alarms)", azure: "Azure Data Explorer (or Fabric Eventhouse)", aws: "Amazon Timestream for InfluxDB", gcp: "BigQuery",
    pilot: "Dev SKU, ~50 GB/year", prod: "2 nodes, ~1 TB/year for 5 plants at 1 s tags", why: "Fast time-window queries around a fault" },
  { layer: "Plant model", need: "Knowledge graph / ontology (optional)", azure: "Azure Cosmos DB for Apache Gremlin (or Postgres + Apache AGE)", aws: "Amazon Neptune", gcp: "Spanner Graph",
    pilot: "Postgres is enough", prod: "Smallest HA tier", why: "Station → equipment → failure mode → control links" },
  { layer: "Metadata", need: "Data catalog, lineage, glossary (OpenMetadata)", azure: "OpenMetadata on Container Apps (or Microsoft Purview)", aws: "OpenMetadata on ECS (or AWS Glue Data Catalog)", gcp: "OpenMetadata on Cloud Run (or Dataplex)",
    pilot: "Server 2 vCPU, 4 GiB + Postgres + search: ~4 vCPU, 8 GiB", prod: "~8 vCPU, 16 GiB + ingestion jobs", why: "Agent knows which SAP field means what, and where it came from" },
  { layer: "Storage", need: "Files: lab PDFs, images, exports, backups", azure: "Azure Blob Storage (ADLS Gen2)", aws: "Amazon S3", gcp: "Cloud Storage",
    pilot: "~500 GB", prod: "~5 TB, lifecycle to cool tier", why: "Raw evidence kept as it arrived" },
  { layer: "Messaging", need: "Stream in from plants", azure: "Azure Event Hubs (Standard)", aws: "Amazon Kinesis or MSK Serverless", gcp: "Pub/Sub",
    pilot: "1 throughput unit", prod: "2–4 throughput units", why: "Decouples plants from the cloud services" },
  { layer: "Messaging", need: "Cache + job queue", azure: "Azure Cache for Redis (Standard C1)", aws: "Amazon ElastiCache for Redis", gcp: "Memorystore for Redis",
    pilot: "1 GB", prod: "6 GB, replicated", why: "Queues agent jobs; caches SAP lookups" },
  { layer: "Integration", need: "SAP, ServiceNow, email", azure: "API Management + Logic Apps", aws: "API Gateway + EventBridge", gcp: "Apigee + Eventarc",
    pilot: "Lowest tier", prod: "Standard tier", why: "OAuth to ServiceNow, SAP OData, throttling, one audit point" },
  // Platform
  { layer: "Security", need: "Secrets and keys", azure: "Azure Key Vault", aws: "AWS Secrets Manager + KMS", gcp: "Secret Manager + Cloud KMS",
    pilot: "1 vault", prod: "1 vault per environment, customer-managed keys", why: "No secret in code or config" },
  { layer: "Security", need: "Sign-in and service identity", azure: "Microsoft Entra ID + managed identities", aws: "IAM Identity Center + IAM roles", gcp: "Cloud Identity + service accounts",
    pilot: "SSO for ~20 users", prod: "SSO, groups mapped to plant roles", why: "Staff use existing accounts; services hold no passwords" },
  { layer: "Network", need: "Private network to the plants", azure: "VNet, Private Endpoints, Azure Firewall, VPN or ExpressRoute", aws: "VPC, PrivateLink, Network Firewall, VPN or Direct Connect", gcp: "VPC, Private Service Connect, Cloud NGFW, VPN or Interconnect",
    pilot: "Site-to-site VPN", prod: "Dedicated link per region", why: "Databases and models have no public address" },
  { layer: "Network", need: "Web entry + WAF", azure: "Azure Front Door + WAF", aws: "Application Load Balancer + AWS WAF", gcp: "Cloud Load Balancing + Cloud Armor",
    pilot: "1 endpoint", prod: "1 endpoint, geo rules", why: "Only the web app is reachable from outside" },
  { layer: "Operations", need: "Logs, metrics, traces, LLM traces", azure: "Azure Monitor + Application Insights + Log Analytics", aws: "Amazon CloudWatch + X-Ray", gcp: "Cloud Logging + Monitoring + Trace",
    pilot: "~10 GB logs/month; Langfuse container for LLM traces", prod: "~100 GB/month, 90-day retention", why: "See each agent step, cost and latency" },
  { layer: "Operations", need: "Images and deploys", azure: "Azure Container Registry + GitHub Actions", aws: "Amazon ECR + GitHub Actions", gcp: "Artifact Registry + Cloud Build",
    pilot: "Basic", prod: "Standard, image scanning", why: "Same images promoted dev → test → prod" },
];

export const TOTALS = {
  pilot: "≈14 vCPU, ~44 GiB RAM in the cloud + 1 edge VM; ~1 TB storage",
  prod: "≈50–70 vCPU, ~200 GiB RAM in the cloud + 1 edge VM per plant; ~7 TB storage",
};
