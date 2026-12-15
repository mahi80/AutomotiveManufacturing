"use client";

// Official cloud service icons (from @likec4/icons, MIT, which repackages the vendors' architecture icon sets),
// plus two logos from Iconify and a plain PLC symbol, so no vendor mark is redrawn by hand.
import type { ReactElement, SVGProps } from "react";
import iconify from "@/lib/iconify.json";
import AwsAppFlow from "@likec4/icons/aws/app-flow";
import AwsCloudFront from "@likec4/icons/aws/cloud-front";
import AwsCloudWatch from "@likec4/icons/aws/cloud-watch";
import AwsDirectConnect from "@likec4/icons/aws/direct-connect";
import AwsElasticContainerRegistry from "@likec4/icons/aws/elastic-container-registry";
import AwsFargate from "@likec4/icons/aws/fargate";
import AwsIamIdentityCenter from "@likec4/icons/aws/iam-identity-center";
import AwsIoTCore from "@likec4/icons/aws/io-t-core";
import AwsPrivateLink from "@likec4/icons/aws/private-link";
import AwsRds from "@likec4/icons/aws/rds";
import AwsSecretsManager from "@likec4/icons/aws/secrets-manager";
import AwsSimpleStorageService from "@likec4/icons/aws/simple-storage-service";
import AzureApplicationInsights from "@likec4/icons/azure/application-insights";
import AzureAzureDatabasePostgreSqlServer from "@likec4/icons/azure/azure-database-postgre-sql-server";
import AzureAzureOpenAi from "@likec4/icons/azure/azure-open-ai";
import AzureContainerAppsEnvironments from "@likec4/icons/azure/container-apps-environments";
import AzureContainerRegistries from "@likec4/icons/azure/container-registries";
import AzureDataFactories from "@likec4/icons/azure/data-factories";
import AzureEntraManagedIdentities from "@likec4/icons/azure/entra-managed-identities";
import AzureEventGridTopics from "@likec4/icons/azure/event-grid-topics";
import AzureExpressRouteCircuits from "@likec4/icons/azure/express-route-circuits";
import AzureFrontDoorAndCdnProfiles from "@likec4/icons/azure/front-door-and-cdn-profiles";
import AzureKeyVaults from "@likec4/icons/azure/key-vaults";
import AzurePrivateEndpoints from "@likec4/icons/azure/private-endpoints";
import AzureStorageAccounts from "@likec4/icons/azure/storage-accounts";
import GcpArtifactRegistry from "@likec4/icons/gcp/artifact-registry";
import GcpCloudArmor from "@likec4/icons/gcp/cloud-armor";
import GcpCloudInterconnect from "@likec4/icons/gcp/cloud-interconnect";
import GcpCloudMonitoring from "@likec4/icons/gcp/cloud-monitoring";
import GcpCloudRun from "@likec4/icons/gcp/cloud-run";
import GcpCloudSql from "@likec4/icons/gcp/cloud-sql";
import GcpCloudStorage from "@likec4/icons/gcp/cloud-storage";
import GcpComputeEngine from "@likec4/icons/gcp/compute-engine";
import GcpConnectors from "@likec4/icons/gcp/connectors";
import GcpIdentityAwareProxy from "@likec4/icons/gcp/identity-aware-proxy";
import GcpPrivateServiceConnect from "@likec4/icons/gcp/private-service-connect";
import GcpPubSub from "@likec4/icons/gcp/pub-sub";
import GcpSecretManager from "@likec4/icons/gcp/secret-manager";
import GcpVertexAi from "@likec4/icons/gcp/vertex-ai";
import TechGithubActions from "@likec4/icons/tech/github-actions";
import TechPostgresql from "@likec4/icons/tech/postgresql";
import TechSap from "@likec4/icons/tech/sap";

type Icon = (p: SVGProps<SVGSVGElement>) => ReactElement;

function fromIconify(key: keyof typeof iconify): Icon {
  const i = iconify[key];
  return (p) => <svg viewBox={`0 0 ${i.w} ${i.h}`} {...p} dangerouslySetInnerHTML={{ __html: i.body }} />;
}

const Plc: Icon = (p) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="#f59e0b" strokeWidth={1.6} {...p}>
    <rect x="3" y="4" width="18" height="16" rx="2" /><path d="M7 9h4M7 13h10M7 16h6" /><circle cx="16.5" cy="9" r="1.4" fill="#34d399" stroke="none" />
  </svg>
);

export const ICONS: Record<string, Icon> = {
  "aws/app-flow": AwsAppFlow as Icon,
  "aws/cloud-front": AwsCloudFront as Icon,
  "aws/cloud-watch": AwsCloudWatch as Icon,
  "aws/direct-connect": AwsDirectConnect as Icon,
  "aws/elastic-container-registry": AwsElasticContainerRegistry as Icon,
  "aws/fargate": AwsFargate as Icon,
  "aws/iam-identity-center": AwsIamIdentityCenter as Icon,
  "aws/io-t-core": AwsIoTCore as Icon,
  "aws/private-link": AwsPrivateLink as Icon,
  "aws/rds": AwsRds as Icon,
  "aws/secrets-manager": AwsSecretsManager as Icon,
  "aws/simple-storage-service": AwsSimpleStorageService as Icon,
  "azure/application-insights": AzureApplicationInsights as Icon,
  "azure/azure-database-postgre-sql-server": AzureAzureDatabasePostgreSqlServer as Icon,
  "azure/azure-open-ai": AzureAzureOpenAi as Icon,
  "azure/container-apps-environments": AzureContainerAppsEnvironments as Icon,
  "azure/container-registries": AzureContainerRegistries as Icon,
  "azure/data-factories": AzureDataFactories as Icon,
  "azure/entra-managed-identities": AzureEntraManagedIdentities as Icon,
  "azure/event-grid-topics": AzureEventGridTopics as Icon,
  "azure/express-route-circuits": AzureExpressRouteCircuits as Icon,
  "azure/front-door-and-cdn-profiles": AzureFrontDoorAndCdnProfiles as Icon,
  "azure/key-vaults": AzureKeyVaults as Icon,
  "azure/private-endpoints": AzurePrivateEndpoints as Icon,
  "azure/storage-accounts": AzureStorageAccounts as Icon,
  "gcp/artifact-registry": GcpArtifactRegistry as Icon,
  "gcp/cloud-armor": GcpCloudArmor as Icon,
  "gcp/cloud-interconnect": GcpCloudInterconnect as Icon,
  "gcp/cloud-monitoring": GcpCloudMonitoring as Icon,
  "gcp/cloud-run": GcpCloudRun as Icon,
  "gcp/cloud-sql": GcpCloudSql as Icon,
  "gcp/cloud-storage": GcpCloudStorage as Icon,
  "gcp/compute-engine": GcpComputeEngine as Icon,
  "gcp/connectors": GcpConnectors as Icon,
  "gcp/identity-aware-proxy": GcpIdentityAwareProxy as Icon,
  "gcp/private-service-connect": GcpPrivateServiceConnect as Icon,
  "gcp/pub-sub": GcpPubSub as Icon,
  "gcp/secret-manager": GcpSecretManager as Icon,
  "gcp/vertex-ai": GcpVertexAi as Icon,
  "tech/github-actions": TechGithubActions as Icon,
  "tech/postgresql": TechPostgresql as Icon,
  "tech/sap": TechSap as Icon,
  "x/aws-bedrock": fromIconify("aws-bedrock"),
  plc: Plc,
};

export function CloudIcon({ k, size = 30 }: { k: string; size?: number }) {
  const I = ICONS[k];
  return I ? <I width={size} height={size} aria-hidden /> : null;
}
