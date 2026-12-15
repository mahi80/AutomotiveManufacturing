// The cloud deployment as a zone diagram: plant zones on the left (Purdue-style OT edge and DMZ),
// the customer's cloud account on the right, split into planes. Every item names its service in each cloud.
import type { CloudId } from "./cloud";

type Per<T> = T | Record<CloudId, T>;
export interface Item { id: string; name: Per<string>; icon: Per<string>; what: string }
export interface Zone { id: string; title: string; note?: Per<string>; x: number; y: number; w: number; h: number; cols: number; tone: string; cloud?: boolean; items: Item[] }
export interface Flow { id: string; from: string; to: string; label: string; pts: [number, number][]; kind: "sap" | "plc" | "app" | "ai" | "ops" | "sec" }

export const pick = <T,>(v: Per<T>, c: CloudId): T => (typeof v === "object" && v !== null && "azure" in (v as object) ? (v as Record<CloudId, T>)[c] : (v as T));
const c3 = <T,>(azure: T, aws: T, gcp: T): Record<CloudId, T> => ({ azure, aws, gcp });

export const W = 1600, H = 920;
export const CLOUD_BOX = { x: 350, y: 12, w: 1238, h: 896 };

export const ZONES: Zone[] = [
  // ---- outside the cloud: people, plant and enterprise systems ----
  { id: "users", title: "Users", note: "Plant and head office", x: 12, y: 12, w: 322, h: 150, cols: 3, tone: "#475569", items: [
    { id: "u-qe", name: "Quality engineer", icon: "g/user", what: "Reviews the AI's finding, checks every cited record and approves the 8D." },
    { id: "u-cio", name: "CIO / IT", icon: "g/user", what: "Owns access, the cloud account and the read-only connections." },
    { id: "u-head", name: "Plant / quality head", icon: "g/chart", what: "Sees issues, lots at risk and cost of poor quality across plants." },
  ] },
  { id: "ot", title: "Zone 1–2 · OT edge", note: "On the plant floor", x: 12, y: 178, w: 322, h: 250, cols: 3, tone: "#d97706", items: [
    { id: "plc", name: "PLC controllers", icon: "g/plc", what: "Furnaces, mills, robots and presses. Untouched: nothing is written to a PLC." },
    { id: "scada", name: "Ignition SCADA", icon: "g/scada", what: "Already collects tag values, alarms and history from the PLCs." },
    { id: "opc", name: "OPC UA", icon: "g/opc", what: "Ignition's OPC UA server, or Kepware, where the PLCs speak OPC UA." },
    { id: "mqtt", name: "MQTT Sparkplug B", icon: "g/stream", what: "Ignition publishes tag changes as they happen. We only subscribe." },
    { id: "hist", name: "Tag historian", icon: "g/db", what: "History for any time window, fetched when an investigation needs it." },
    { id: "edgeai", name: "Edge vision (optional)", icon: "g/eye", what: "Camera defect detection at the line, where a plant already has cameras." },
  ] },
  { id: "dmz", title: "Zone 3 · Industrial DMZ", note: "Between plant and cloud", x: 12, y: 444, w: 322, h: 200, cols: 3, tone: "#b45309", items: [
    { id: "gw", name: c3("Azure IoT Operations", "AWS IoT Greengrass", "Edge connector VM"), icon: c3("azure/azure-io-t-operations", "aws/io-t-greengrass", "gcp/compute-engine"), what: "Site connector inside the plant network. Sends data out over a private link; no inbound ports are opened at the plant." },
    { id: "broker", name: "Secure data broker", icon: "g/shield", what: "Buffers data if the link drops, so nothing is lost on a network outage." },
    { id: "shir", name: c3("Self-hosted integration runtime", "SAP connector agent", "Integration connector agent"), icon: c3("azure/data-factories", "aws/app-flow", "gcp/connectors"), what: "Reaches on-premise SAP and MES over the plant network with a read-only account." },
  ] },
  { id: "ent", title: "Enterprise systems", note: "On premises or private cloud", x: 12, y: 660, w: 322, h: 248, cols: 3, tone: "#0284c7", items: [
    { id: "sap", name: "SAP S/4HANA or ECC", icon: "tech/sap", what: "Quality notifications, inspection lots, orders, goods movements and deliveries. Read through a read-only role." },
    { id: "mes", name: "MES / LIMS / QMS", icon: "g/db", what: "Line records, lab results and existing CAPAs. Read-only views or APIs." },
    { id: "files", name: "Spreadsheets", icon: "g/doc", what: "Complaint logs and inspection sheets, to start in week one." },
  ] },

  // ---- inside the customer's cloud account ----
  { id: "net", title: "Network and security", x: 368, y: 52, w: 1202, h: 74, cols: 6, tone: "#64748b", cloud: true, items: [
    { id: "vnet", name: c3("Virtual network", "VPC", "VPC network"), icon: c3("azure/virtual-networks", "aws/virtual-private-cloud", "gcp/virtual-private-cloud"), what: "Everything runs on a private network in your account." },
    { id: "link", name: c3("ExpressRoute / VPN", "Direct Connect / VPN", "Interconnect / Cloud VPN"), icon: c3("azure/express-route-circuits", "aws/direct-connect", "gcp/cloud-interconnect"), what: "The private connection from the plant. Plant data never crosses the public internet." },
    { id: "pe", name: c3("Private endpoints", "PrivateLink", "Private Service Connect"), icon: c3("azure/private-endpoints", "aws/private-link", "gcp/private-service-connect"), what: "Database, storage, model and secrets have no public address." },
    { id: "fw", name: c3("Azure Firewall", "Network Firewall", "Cloud firewall"), icon: c3("azure/firewalls", "aws/network-firewall", "gcp/cloud-firewall-rules"), what: "Only allowed traffic leaves or enters the network." },
    { id: "nsg", name: c3("Network security groups", "Security groups", "Firewall rules"), icon: c3("azure/network-security-groups", "aws/virtual-private-cloud", "gcp/cloud-firewall-rules"), what: "Each service only talks to the services it needs." },
    { id: "ddos", name: c3("DDoS Protection", "AWS Shield", "Cloud Armor"), icon: c3("azure/ddo-s-protection-plans", "aws/shield", "gcp/cloud-armor"), what: "Protects the one public entry point from floods." },
  ] },
  { id: "edge", title: "Access and edge", x: 368, y: 142, w: 250, h: 418, cols: 2, tone: "#0369a1", cloud: true, items: [
    { id: "idp", name: c3("Microsoft Entra ID", "IAM Identity Center", "Identity Platform"), icon: c3("azure/entra-managed-identities", "aws/iam-identity-center", "gcp/identity-platform"), what: "Sign-in with existing company accounts. Roles decide who can approve an 8D." },
    { id: "fd", name: c3("Front Door + WAF", "CloudFront + WAF", "Load Balancing + Armor"), icon: c3("azure/front-door-and-cdn-profiles", "aws/cloud-front", "gcp/cloud-load-balancing"), what: "The only public entry: TLS, web firewall and rate limits." },
    { id: "apim", name: c3("API Management", "API Gateway", "Apigee"), icon: c3("azure/api-management-services", "aws/api-gateway", "gcp/apigee-api-platform"), what: "Checks the sign-in token, limits rates and routes calls to the right service." },
    { id: "ui", name: "3D twin + Maya", icon: "tech/nextjs", what: "The web app: the twin, the architecture view and Maya, the guide." },
    { id: "rbac", name: "RBAC + conditional access", icon: "g/shield", what: "Approvers, viewers and admins see only what their role allows." },
  ] },
  { id: "ctl", title: "Control plane · LangGraph", note: c3("Runs on Azure Container Apps", "Runs on ECS with Fargate", "Runs on Cloud Run"), x: 634, y: 142, w: 392, h: 418, cols: 3, tone: "#7c3aed", cloud: true, items: [
    { id: "api", name: "FastAPI service", icon: "tech/fast-api", what: "Investigation API: complaints, runs, evidence and approvals." },
    { id: "orch", name: "Agent orchestrator", icon: "g/agent", what: "LangGraph state machine: frame the problem, plan, test hypotheses, verify, scope, draft." },
    { id: "llm", name: c3("Azure OpenAI", "Amazon Bedrock", "Vertex AI"), icon: c3("azure/azure-open-ai", "x/aws-bedrock", "gcp/vertex-ai"), what: "The language model, in your account. Your records are not used to train it." },
    { id: "planner", name: "Query planner", icon: "g/list", what: "Turns a hypothesis into the records it needs: which tables, which time window." },
    { id: "t2s", name: "SQL / SPARQL generator", icon: "g/sql", what: "Writes the query against the plant model, not raw SAP tables." },
    { id: "ast", name: "Query AST validator", icon: "g/check", what: "Parses every query; only reads on allowed tables pass." },
    { id: "sandbox", name: "Query sandbox", icon: "g/box", what: "Runs queries read-only, with row limits and timeouts." },
    { id: "policy", name: "Policy & safety", icon: "g/shield", what: "Blocks actions outside the plant's rules and the user's role." },
    { id: "ledger", name: "Evidence ledger + checker", icon: "g/check", what: "Every claim cites a record; a deterministic checker re-reads it. Claims without a record are dropped." },
    { id: "cost", name: "Token & cost guard", icon: "g/coin", what: "Caps model spend per investigation and per day." },
    { id: "mcp", name: "MCP tool server", icon: "g/plug", what: "The agent's tools (records, readings, genealogy) behind one allow-list." },
    { id: "score", name: "Confidence scoring", icon: "g/chart", what: "Ranks causes by evidence, so engineers see the strongest first." },
  ] },
  { id: "data", title: "Data plane · Zone 4", x: 1042, y: 142, w: 262, h: 418, cols: 2, tone: "#0284c7", cloud: true, items: [
    { id: "pipe", name: c3("Data Factory", "AppFlow + Glue", "Integration Connectors"), icon: c3("azure/data-factories", "aws/app-flow", "gcp/connectors"), what: "Delta pulls of changed SAP quality records, lab results and files." },
    { id: "stream", name: c3("Event Hubs / Event Grid", "IoT Core + Kinesis", "Pub/Sub"), icon: c3("azure/event-hubs", "aws/kinesis", "gcp/pub-sub"), what: "Receives machine values and alarms as they happen." },
    { id: "lake", name: c3("ADLS Gen2", "Amazon S3", "Cloud Storage"), icon: c3("azure/storage-accounts", "aws/simple-storage-service", "gcp/cloud-storage"), what: "Raw landing zone for exports and history; reports are kept for audits." },
    { id: "pg", name: c3("Azure Database for PostgreSQL", "RDS for PostgreSQL", "Cloud SQL for PostgreSQL"), icon: c3("azure/azure-database-postgre-sql-server", "aws/rds", "gcp/cloud-sql"), what: "Plant data store: lots, readings, complaints, the evidence ledger and approvals." },
    { id: "wh", name: c3("Fabric / Synapse (optional)", "Redshift (optional)", "BigQuery (optional)"), icon: c3("azure/azure-synapse-analytics", "aws/redshift", "gcp/big-query"), what: "Only if you already run a warehouse; the twin can read from it." },
    { id: "fn", name: c3("Azure Functions", "AWS Lambda", "Cloud Functions"), icon: c3("azure/function-apps", "aws/lambda", "gcp/cloud-functions"), what: "Small jobs: rule checks on new readings, alerts to the twin." },
  ] },
  { id: "sem", title: "Metadata and semantic layer", x: 1320, y: 142, w: 250, h: 418, cols: 2, tone: "#6d28d9", cloud: true, items: [
    { id: "onto", name: "Plant ontology + Ontop", icon: "g/graph", what: "One plant model (lot, station, reading, cause) served as a virtual graph over Postgres." },
    { id: "cat", name: c3("Microsoft Purview", "Glue Data Catalog", "Dataplex"), icon: c3("azure/azure-purview-accounts", "aws/glue", "gcp/dataplex"), what: "Catalog and lineage: where each field came from. OpenMetadata works too." },
    { id: "vec", name: c3("Azure AI Search", "OpenSearch", "Vertex Vector Search"), icon: c3("azure/cognitive-search", "aws/open-search-service", "gcp/vertex-ai"), what: "Finds the right tables and past 8Ds by meaning, not only by name." },
    { id: "cache", name: c3("Azure Cache for Redis", "ElastiCache", "Memorystore"), icon: c3("azure/cache-redis", "aws/elasti-cache", "gcp/memorystore"), what: "Keeps repeated lookups fast and cheap." },
    { id: "dq", name: "Data quality monitor", icon: "g/check", what: "Flags late, missing or odd data before the agent relies on it." },
  ] },
  { id: "ops", title: "DevOps and MLOps", x: 368, y: 592, w: 360, h: 140, cols: 2, tone: "#334155", cloud: true, items: [
    { id: "gh", name: "GitHub Actions", icon: "tech/github-actions", what: "Builds, tests and deploys each release; signs in to the cloud with OIDC, no stored keys." },
    { id: "iac", name: c3("Terraform / Bicep", "Terraform / CDK", "Terraform"), icon: "tech/terraform", what: "The whole setup as code, repeatable for the next plant or region." },
    { id: "reg", name: c3("Container Registry", "Amazon ECR", "Artifact Registry"), icon: c3("azure/container-registries", "aws/elastic-container-registry", "gcp/artifact-registry"), what: "Signed, scanned images of every release." },
    { id: "ml", name: c3("Azure Machine Learning", "SageMaker", "Vertex AI"), icon: c3("azure/machine-learning", "aws/sage-maker", "gcp/vertex-ai"), what: "Evaluations, fine-tuning on simulated plants and the model registry." },
  ] },
  { id: "obs", title: "Observability", x: 744, y: 592, w: 360, h: 140, cols: 2, tone: "#334155", cloud: true, items: [
    { id: "mon", name: c3("Azure Monitor", "CloudWatch", "Cloud Monitoring"), icon: c3("azure/monitor", "aws/cloud-watch", "gcp/cloud-monitoring"), what: "Logs, metrics and alerts for every service." },
    { id: "trace", name: c3("Application Insights", "X-Ray", "Cloud Trace"), icon: c3("azure/application-insights", "aws/x-ray", "gcp/trace"), what: "Traces each investigation end to end, with time and cost." },
    { id: "otel", name: "OpenTelemetry", icon: "tech/open-telemetry", what: "One standard for traces, so any tool can read them." },
    { id: "drift", name: "LLM and data drift", icon: "g/chart", what: "Alerts when model answers or incoming data change in a way that matters." },
  ] },
  { id: "gov", title: "Governance and human in the loop", x: 1120, y: 592, w: 450, h: 140, cols: 2, tone: "#be185d", cloud: true, items: [
    { id: "hitl", name: "Engineer approval", icon: "g/user", what: "Nothing goes to a customer or SAP until an engineer approves the 8D." },
    { id: "fb", name: "Feedback store", icon: "g/db", what: "Edits and rejections become training and test cases." },
    { id: "prompts", name: "Prompt registry + evals", icon: "g/list", what: "Versioned prompts, scored against plants where the true cause is known." },
    { id: "audit", name: c3("Audit logs (Log Analytics)", "CloudTrail", "Cloud Audit Logs"), icon: c3("azure/log-analytics-workspaces", "aws/cloud-trail", "gcp/cloud-audit-logs"), what: "Who asked what, which records were read, who approved." },
  ] },
  { id: "sec", title: "Secrets, privacy and recovery", x: 368, y: 748, w: 1202, h: 148, cols: 6, tone: "#047857", cloud: true, items: [
    { id: "kv", name: c3("Azure Key Vault", "Secrets Manager + KMS", "Secret Manager + KMS"), icon: c3("azure/key-vaults", "aws/secrets-manager", "gcp/secret-manager"), what: "SAP and database credentials, read by the services' own identity. No secrets in code." },
    { id: "mi", name: c3("Managed identities", "IAM roles", "Service accounts"), icon: c3("azure/entra-managed-identities", "aws/identity-and-access-management", "gcp/identity-and-access-management"), what: "Services prove who they are without passwords." },
    { id: "mask", name: c3("Purview data masking", "Amazon Macie", "Sensitive Data Protection"), icon: c3("azure/azure-purview-accounts", "aws/macie", "gcp/data-loss-prevention-api"), what: "Finds and masks personal data before it reaches the model." },
    { id: "dr", name: c3("Geo-redundant backup", "AWS Backup", "Backup and DR"), icon: c3("azure/backup-vault", "aws/backup", "gcp/cloud-storage"), what: "Backups in a second region, restore tested." },
    { id: "def", name: c3("Defender for Cloud", "Security Hub", "Security Command Center"), icon: c3("azure/microsoft-defender-for-cloud", "aws/security-hub", "gcp/security-command-center"), what: "Continuous checks of the whole setup against security baselines." },
    { id: "region", name: "Your region", icon: "g/pin", what: "Data stays in the region you choose, for example India for data residency." },
  ] },
];

export const FLOWS: Flow[] = [
  { id: "f-ot-dmz", from: "ot", to: "dmz", kind: "plc", label: "Tags, alarms", pts: [[173, 428], [173, 444]] },
  { id: "f-dmz-data", from: "dmz", to: "data", kind: "plc", label: "Private link: machine values, SAP records", pts: [[334, 566], [1090, 566], [1090, 560]] },
  { id: "f-ent-dmz", from: "ent", to: "dmz", kind: "sap", label: "Read-only OData / RFC", pts: [[173, 660], [173, 644]] },
  { id: "f-users-edge", from: "users", to: "edge", kind: "app", label: "Sign in (SSO)", pts: [[334, 87], [350, 87], [350, 200], [368, 200]] },
  { id: "f-edge-ctl", from: "edge", to: "ctl", kind: "app", label: "Checked token", pts: [[618, 300], [634, 300]] },
  { id: "f-ctl-data", from: "ctl", to: "data", kind: "ai", label: "Read-only queries", pts: [[1026, 260], [1042, 260]] },
  { id: "f-data-sem", from: "data", to: "sem", kind: "sap", label: "Mapped to the plant model", pts: [[1304, 360], [1320, 360]] },
  { id: "f-sem-ctl", from: "sem", to: "ctl", kind: "ai", label: "Semantic retrieval", pts: [[1445, 142], [1445, 134], [830, 134], [830, 142]] },
  { id: "f-ctl-gov", from: "ctl", to: "gov", kind: "ai", label: "Draft 8D for approval", pts: [[1010, 560], [1010, 580], [1345, 580], [1345, 592]] },
  { id: "f-ops-ctl", from: "ops", to: "ctl", kind: "ops", label: "Deploy", pts: [[700, 592], [700, 560]] },
  { id: "f-ctl-obs", from: "ctl", to: "obs", kind: "ops", label: "Traces", pts: [[924, 560], [924, 592]] },
  { id: "f-sec-all", from: "sec", to: "ctl", kind: "sec", label: "Secrets by identity", pts: [[968, 748], [968, 732]] },
];

export interface ZStep { title: string; text: (n: (id: string) => string, c: CloudId) => string; zones: string[]; flows: string[] }
export const ZSTORY: ZStep[] = [
  { title: "On the plant floor", text: () => "PLCs and Ignition stay as they are. Ignition publishes tag changes over MQTT Sparkplug B and keeps history. We only subscribe; nothing is written to a PLC.", zones: ["ot"], flows: [] },
  { title: "The industrial DMZ", text: (n) => `${n("gw")} sits between the plant and the cloud, with ${n("shir")} reaching SAP and MES read-only. Nothing opens an inbound port at the plant.`, zones: ["ot", "dmz", "ent"], flows: ["f-ot-dmz", "f-ent-dmz"] },
  { title: "A private link into your cloud", text: (n) => `Data travels over ${n("link")} into a private network. ${n("pe")} keep the database, storage and model off the internet.`, zones: ["dmz", "net", "data"], flows: ["f-dmz-data"] },
  { title: "The data plane", text: (n) => `${n("pipe")} pulls changed SAP records; ${n("stream")} takes machine values. Both land in ${n("pg")}, joined by lot and time, with raw files in ${n("lake")}.`, zones: ["data"], flows: ["f-dmz-data"] },
  { title: "One plant model", text: (n) => `The plant ontology is served by Ontop over Postgres. ${n("cat")} keeps lineage, and ${n("vec")} finds the right tables and past 8Ds by meaning.`, zones: ["data", "sem"], flows: ["f-data-sem"] },
  { title: "Users come in", text: (n) => `People sign in with ${n("idp")}. Calls pass ${n("fd")} and ${n("apim")}, which checks the token and the role.`, zones: ["users", "edge"], flows: ["f-users-edge", "f-edge-ctl"] },
  { title: "The control plane", text: (n, c) => `The LangGraph agent runs on ${c === "azure" ? "Azure Container Apps" : c === "aws" ? "ECS on Fargate" : "Cloud Run"} and calls ${n("llm")}. Every query is parsed and run read-only in a sandbox; every claim cites a record that a separate checker re-reads.`, zones: ["ctl", "sem", "data"], flows: ["f-ctl-data", "f-sem-ctl"] },
  { title: "A person decides", text: () => "The draft 8D goes to an engineer. Approvals, edits and rejections are logged and feed the evaluation set.", zones: ["ctl", "gov"], flows: ["f-ctl-gov"] },
  { title: "Running it safely", text: (n) => `${n("gh")} deploys signed images from ${n("reg")}. ${n("mon")} and ${n("trace")} show every run, its time and its cost. Secrets live in ${n("kv")}.`, zones: ["ops", "obs", "sec"], flows: ["f-ops-ctl", "f-ctl-obs", "f-sec-all"] },
];

export function findItem(id: string): { item: Item; zone: Zone } | null {
  for (const zone of ZONES) { const item = zone.items.find((i) => i.id === id); if (item) return { item, zone }; }
  return null;
}
/** The tour, worded for the chosen cloud, in the same shape as the data-flow tour. */
export function zoneStory(c: CloudId) {
  const n = (id: string) => { const f = findItem(id); return f ? pick(f.item.name, c) : id; };
  return ZSTORY.map((s) => ({ title: s.title, text: s.text(n, c), nodes: s.zones, links: s.flows.map((f) => [f, f] as [string, string]) }));
}
