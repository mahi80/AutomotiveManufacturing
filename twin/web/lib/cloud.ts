// The deployment view under the data-flow view: the same solution placed in Azure, AWS or Google Cloud.
// Everything runs in the customer's own account, on a private network, reading from the plant over a private link.

export type CloudId = "azure" | "aws" | "gcp";
export const CLOUDS: { id: CloudId; label: string; color: string; account: string; link: string }[] = [
  { id: "azure", label: "Azure", color: "#0078d4", account: "Your Azure subscription · private virtual network", link: "Site-to-site VPN or ExpressRoute" },
  { id: "aws", label: "AWS", color: "#e07b00", account: "Your AWS account · private VPC", link: "Site-to-Site VPN or Direct Connect" },
  { id: "gcp", label: "Google Cloud", color: "#1a73e8", account: "Your Google Cloud project · private VPC", link: "Cloud VPN or Interconnect" },
];

export interface Service { name: string; icon: string; note: string }
export interface CloudNode {
  id: string; x: number; z: number; zone: string; role: string; why: string;
  services: Record<CloudId, Service>;
}

// The cloud section sits below the data flow: z from about 15 to 33.
export const CZ = 24;
export const ZONES = [
  { id: "site", title: "Plant site", x: -17, w: 6.6 },
  { id: "ingest", title: "Ingest", x: -8.5, w: 6.2 },
  { id: "app", title: "Application", x: -2, w: 6.2 },
  { id: "data", title: "Data and plant model", x: 4.5, w: 6.2 },
  { id: "ai", title: "AI and secrets", x: 11, w: 6.2 },
  { id: "ops", title: "Operations", x: 17.5, w: 6.2 },
];
const X = Object.fromEntries(ZONES.map((z) => [z.id, z.x])) as Record<string, number>;
const row = (r: number) => CZ - 6 + r * 6;

const same = (s: Service): Record<CloudId, Service> => ({ azure: s, aws: s, gcp: s });

export const CNODES: CloudNode[] = [
  { id: "sap", zone: "site", x: X.site, z: row(0), role: "SAP ERP", why: "Stays where it is. A read-only SAP user is the only change.",
    services: same({ name: "SAP S/4HANA or ECC", icon: "tech/sap", note: "Read-only role" }) },
  { id: "ign", zone: "site", x: X.site, z: row(1), role: "Ignition", why: "Ignition keeps collecting from the PLCs. We subscribe to its tags; nothing is written back.",
    services: same({ name: "Ignition gateway", icon: "plc", note: "MQTT Sparkplug B out" }) },
  { id: "gw", zone: "site", x: X.site, z: row(2), role: "Site connector", why: "A small connector inside the plant network, so SAP and Ignition never open ports to the internet.",
    services: {
      azure: { name: "Self-hosted integration runtime", icon: "azure/data-factories", note: "Windows or Linux VM on site" },
      aws: { name: "IoT Greengrass + connector VM", icon: "aws/io-t-core", note: "Edge runtime on site" },
      gcp: { name: "Connector VM on site", icon: "gcp/compute-engine", note: "Private, outbound only" },
    } },

  { id: "net", zone: "ingest", x: X.ingest, z: row(0), role: "Private connection", why: "Plant to cloud traffic stays on a private link, never on the public internet.",
    services: {
      azure: { name: "ExpressRoute / VPN gateway", icon: "azure/express-route-circuits", note: "Private peering" },
      aws: { name: "Direct Connect / Site-to-Site VPN", icon: "aws/direct-connect", note: "Into the VPC" },
      gcp: { name: "Interconnect / Cloud VPN", icon: "gcp/cloud-interconnect", note: "Into the VPC" },
    } },
  { id: "pipe", zone: "ingest", x: X.ingest, z: row(1), role: "SAP and file pipelines", why: "Scheduled delta pulls of the SAP quality tables, lab results and spreadsheets.",
    services: {
      azure: { name: "Azure Data Factory", icon: "azure/data-factories", note: "SAP OData / CDS connector" },
      aws: { name: "Amazon AppFlow", icon: "aws/app-flow", note: "SAP OData connector" },
      gcp: { name: "Integration Connectors", icon: "gcp/connectors", note: "SAP connector" },
    } },
  { id: "mqtt", zone: "ingest", x: X.ingest, z: row(2), role: "Machine values", why: "Receives Ignition tag changes and alarms as they happen.",
    services: {
      azure: { name: "Event Grid MQTT broker", icon: "azure/event-grid-topics", note: "Or IoT Hub" },
      aws: { name: "AWS IoT Core", icon: "aws/io-t-core", note: "MQTT broker" },
      gcp: { name: "Pub/Sub", icon: "gcp/pub-sub", note: "Via an MQTT bridge" },
    } },

  { id: "edge", zone: "app", x: X.app, z: row(0), role: "Front door and firewall", why: "The only public entry: TLS, web application firewall and rate limits.",
    services: {
      azure: { name: "Front Door + WAF", icon: "azure/front-door-and-cdn-profiles", note: "Or Application Gateway" },
      aws: { name: "CloudFront + AWS WAF", icon: "aws/cloud-front", note: "Or an ALB" },
      gcp: { name: "Load Balancing + Cloud Armor", icon: "gcp/cloud-armor", note: "TLS and WAF" },
    } },
  { id: "apps", zone: "app", x: X.app, z: row(1), role: "The solution's containers", why: "Investigation API (FastAPI), LangGraph agent, Ontop endpoint and the 3D twin, as containers that scale to zero at night.",
    services: {
      azure: { name: "Azure Container Apps", icon: "azure/container-apps-environments", note: "API · agent · Ontop · twin" },
      aws: { name: "ECS on Fargate", icon: "aws/fargate", note: "API · agent · Ontop · twin" },
      gcp: { name: "Cloud Run", icon: "gcp/cloud-run", note: "API · agent · Ontop · twin" },
    } },
  { id: "idp", zone: "app", x: X.app, z: row(2), role: "Sign-in", why: "Your staff sign in with the accounts they already have. Roles decide who can approve an 8D.",
    services: {
      azure: { name: "Microsoft Entra ID", icon: "azure/entra-managed-identities", note: "SSO, managed identities" },
      aws: { name: "IAM Identity Center", icon: "aws/iam-identity-center", note: "Or your Entra / Okta" },
      gcp: { name: "Identity-Aware Proxy", icon: "gcp/identity-aware-proxy", note: "Google or Entra sign-in" },
    } },

  { id: "db", zone: "data", x: X.data, z: row(0), role: "Plant data store", why: "Lots, readings, complaints, the evidence ledger and approvals. Postgres, so nothing is locked in.",
    services: {
      azure: { name: "Azure Database for PostgreSQL", icon: "azure/azure-database-postgre-sql-server", note: "Private endpoint" },
      aws: { name: "Amazon RDS for PostgreSQL", icon: "aws/rds", note: "Private subnet" },
      gcp: { name: "Cloud SQL for PostgreSQL", icon: "gcp/cloud-sql", note: "Private IP" },
    } },
  { id: "files", zone: "data", x: X.data, z: row(1), role: "Raw files and reports", why: "Landing zone for exports, and the signed 8D reports.",
    services: {
      azure: { name: "Blob Storage (ADLS Gen2)", icon: "azure/storage-accounts", note: "Encrypted" },
      aws: { name: "Amazon S3", icon: "aws/simple-storage-service", note: "Encrypted" },
      gcp: { name: "Cloud Storage", icon: "gcp/cloud-storage", note: "Encrypted" },
    } },
  { id: "onto", zone: "data", x: X.data, z: row(2), role: "Ontology + Ontop", why: "The plant model and its mappings, served by Ontop as a virtual graph over Postgres. Runs as one of the containers.",
    services: same({ name: "Ontop virtual graph", icon: "tech/postgresql", note: "Container, reads Postgres" }) },

  { id: "llm", zone: "ai", x: X.ai, z: row(0), role: "Language model", why: "A model in your own cloud account. Prompts and records are not used to train it.",
    services: {
      azure: { name: "Azure OpenAI", icon: "azure/azure-open-ai", note: "Private endpoint" },
      aws: { name: "Amazon Bedrock", icon: "x/aws-bedrock", note: "Claude and others, via PrivateLink" },
      gcp: { name: "Vertex AI", icon: "gcp/vertex-ai", note: "Gemini, Claude and others" },
    } },
  { id: "kv", zone: "ai", x: X.ai, z: row(1), role: "Secrets", why: "SAP and database credentials live here, read by the containers' own identity. No secrets in code.",
    services: {
      azure: { name: "Azure Key Vault", icon: "azure/key-vaults", note: "Managed identity access" },
      aws: { name: "AWS Secrets Manager", icon: "aws/secrets-manager", note: "IAM role access" },
      gcp: { name: "Secret Manager", icon: "gcp/secret-manager", note: "Service account access" },
    } },
  { id: "pl", zone: "ai", x: X.ai, z: row(2), role: "Private endpoints", why: "Database, storage, model and secrets are reachable only from inside the private network.",
    services: {
      azure: { name: "Private Endpoints", icon: "azure/private-endpoints", note: "No public access" },
      aws: { name: "AWS PrivateLink", icon: "aws/private-link", note: "VPC endpoints" },
      gcp: { name: "Private Service Connect", icon: "gcp/private-service-connect", note: "No public IPs" },
    } },

  { id: "mon", zone: "ops", x: X.ops, z: row(0), role: "Monitoring", why: "Logs, traces and alerts for every run of the agent, including cost per investigation.",
    services: {
      azure: { name: "Azure Monitor + App Insights", icon: "azure/application-insights", note: "Traces and alerts" },
      aws: { name: "Amazon CloudWatch", icon: "aws/cloud-watch", note: "Logs, metrics, X-Ray" },
      gcp: { name: "Cloud Monitoring", icon: "gcp/cloud-monitoring", note: "Logging and Trace" },
    } },
  { id: "reg", zone: "ops", x: X.ops, z: row(1), role: "Container images", why: "Signed images of each release, scanned before deployment.",
    services: {
      azure: { name: "Azure Container Registry", icon: "azure/container-registries", note: "Signed images" },
      aws: { name: "Amazon ECR", icon: "aws/elastic-container-registry", note: "Image scanning" },
      gcp: { name: "Artifact Registry", icon: "gcp/artifact-registry", note: "Image scanning" },
    } },
  { id: "ci", zone: "ops", x: X.ops, z: row(2), role: "Build and deploy", why: "GitHub Actions builds and deploys with Terraform. Deployment signs in with a short-lived token, no stored keys.",
    services: same({ name: "GitHub Actions + Terraform", icon: "tech/github-actions", note: "OIDC, no stored keys" }) },
];

export interface CloudLink { from: string; to: string; kind: "sap" | "plc" | "app" | "ai" | "ops"; label: string }
export const CLINKS: CloudLink[] = [
  { from: "sap", to: "gw", kind: "sap", label: "Read-only OData / RFC" },
  { from: "ign", to: "gw", kind: "plc", label: "MQTT Sparkplug B" },
  { from: "gw", to: "net", kind: "app", label: "Private link" },
  { from: "net", to: "pipe", kind: "sap", label: "SAP records, files" },
  { from: "net", to: "mqtt", kind: "plc", label: "Machine values" },
  { from: "pipe", to: "db", kind: "sap", label: "Changed records" },
  { from: "mqtt", to: "db", kind: "plc", label: "Readings" },
  { from: "pipe", to: "files", kind: "sap", label: "Raw exports" },
  { from: "db", to: "onto", kind: "app", label: "Mapped to the plant model" },
  { from: "idp", to: "edge", kind: "app", label: "Signed-in users" },
  { from: "edge", to: "apps", kind: "app", label: "HTTPS" },
  { from: "apps", to: "onto", kind: "app", label: "Checked queries" },
  { from: "apps", to: "llm", kind: "ai", label: "Prompts, no training" },
  { from: "kv", to: "apps", kind: "ai", label: "Secrets by identity" },
  { from: "apps", to: "mon", kind: "ops", label: "Traces and logs" },
  { from: "reg", to: "apps", kind: "ops", label: "Signed images" },
  { from: "ci", to: "reg", kind: "ops", label: "Build and push" },
];
export const CLINK_COLOR = { sap: "#0284c7", plc: "#d97706", app: "#7c3aed", ai: "#db2777", ops: "#64748b" };

export interface CloudStep { title: string; text: string; nodes: string[]; links: [string, string][] }
/** The guided tour of the deployment, worded for the chosen cloud. */
export function cloudStory(c: CloudId): CloudStep[] {
  const n = (id: string) => CNODES.find((x) => x.id === id)!.services[c].name;
  const cl = CLOUDS.find((x) => x.id === c)!;
  return [
    { title: "At the plant", text: `SAP and Ignition stay where they are. A small connector inside the plant network reads SAP through a read-only user and subscribes to Ignition's MQTT feed. No inbound ports are opened at the plant. Here that connector is ${n("gw")}.`,
      nodes: ["sap", "ign", "gw"], links: [["sap", "gw"], ["ign", "gw"]] },
    { title: "A private link into your cloud", text: `The connector sends data out over ${cl.link}, into ${cl.account.split(" · ")[0].toLowerCase()}. Nothing travels on the public internet.`,
      nodes: ["gw", "net"], links: [["gw", "net"]] },
    { title: "Ingest", text: `${n("pipe")} pulls changed SAP quality records and files on a schedule. ${n("mqtt")} receives machine values and alarms as they happen.`,
      nodes: ["net", "pipe", "mqtt"], links: [["net", "pipe"], ["net", "mqtt"]] },
    { title: "One plant data store", text: `Both land in ${n("db")}, joined by lot and time. Raw exports go to ${n("files")}. Ontop serves the plant ontology over the database as a virtual graph.`,
      nodes: ["pipe", "mqtt", "db", "files", "onto"], links: [["pipe", "db"], ["mqtt", "db"], ["pipe", "files"], ["db", "onto"]] },
    { title: "The application", text: `People reach the app only through ${n("edge")}, after signing in with ${n("idp")}. The investigation API, the LangGraph agent, Ontop and the 3D twin run on ${n("apps")}.`,
      nodes: ["idp", "edge", "apps", "onto"], links: [["idp", "edge"], ["edge", "apps"], ["apps", "onto"]] },
    { title: "The model and the secrets", text: `The agent calls ${n("llm")} inside your account; your records are not used to train it. Passwords and keys stay in ${n("kv")}, and ${n("pl")} keep the database, storage and model off the public internet.`,
      nodes: ["apps", "llm", "kv", "pl"], links: [["apps", "llm"], ["kv", "apps"]] },
    { title: "Running it", text: `${n("ci")} builds each release into ${n("reg")}. ${n("mon")} traces every investigation, so you can see what the agent did, how long it took and what it cost.`,
      nodes: ["ci", "reg", "apps", "mon"], links: [["ci", "reg"], ["reg", "apps"], ["apps", "mon"]] },
  ];
}
