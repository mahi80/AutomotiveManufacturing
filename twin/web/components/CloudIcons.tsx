"use client";

// Official cloud service icons (from @likec4/icons, MIT, which repackages the vendors' architecture icon sets),
// plus two logos from Iconify and simple line icons for generic parts, so no vendor mark is redrawn by hand.
import type { ReactElement, SVGProps } from "react";
import iconify from "@/lib/iconify.json";
import AwsApiGateway from "@likec4/icons/aws/api-gateway";
import AwsAppFlow from "@likec4/icons/aws/app-flow";
import AwsBackup from "@likec4/icons/aws/backup";
import AwsCloudFront from "@likec4/icons/aws/cloud-front";
import AwsCloudTrail from "@likec4/icons/aws/cloud-trail";
import AwsCloudWatch from "@likec4/icons/aws/cloud-watch";
import AwsDirectConnect from "@likec4/icons/aws/direct-connect";
import AwsElastiCache from "@likec4/icons/aws/elasti-cache";
import AwsElasticContainerRegistry from "@likec4/icons/aws/elastic-container-registry";
import AwsFargate from "@likec4/icons/aws/fargate";
import AwsGlue from "@likec4/icons/aws/glue";
import AwsIamIdentityCenter from "@likec4/icons/aws/iam-identity-center";
import AwsIdentityAndAccessManagement from "@likec4/icons/aws/identity-and-access-management";
import AwsIoTCore from "@likec4/icons/aws/io-t-core";
import AwsIoTGreengrass from "@likec4/icons/aws/io-t-greengrass";
import AwsKinesis from "@likec4/icons/aws/kinesis";
import AwsLambda from "@likec4/icons/aws/lambda";
import AwsMacie from "@likec4/icons/aws/macie";
import AwsNetworkFirewall from "@likec4/icons/aws/network-firewall";
import AwsOpenSearchService from "@likec4/icons/aws/open-search-service";
import AwsPrivateLink from "@likec4/icons/aws/private-link";
import AwsRds from "@likec4/icons/aws/rds";
import AwsRedshift from "@likec4/icons/aws/redshift";
import AwsSageMaker from "@likec4/icons/aws/sage-maker";
import AwsSecretsManager from "@likec4/icons/aws/secrets-manager";
import AwsSecurityHub from "@likec4/icons/aws/security-hub";
import AwsShield from "@likec4/icons/aws/shield";
import AwsSimpleStorageService from "@likec4/icons/aws/simple-storage-service";
import AwsVirtualPrivateCloud from "@likec4/icons/aws/virtual-private-cloud";
import AwsXRay from "@likec4/icons/aws/x-ray";
import AzureApiManagementServices from "@likec4/icons/azure/api-management-services";
import AzureApplicationInsights from "@likec4/icons/azure/application-insights";
import AzureAzureDatabasePostgreSqlServer from "@likec4/icons/azure/azure-database-postgre-sql-server";
import AzureAzureIoTOperations from "@likec4/icons/azure/azure-io-t-operations";
import AzureAzureOpenAi from "@likec4/icons/azure/azure-open-ai";
import AzureAzurePurviewAccounts from "@likec4/icons/azure/azure-purview-accounts";
import AzureAzureSynapseAnalytics from "@likec4/icons/azure/azure-synapse-analytics";
import AzureBackupVault from "@likec4/icons/azure/backup-vault";
import AzureCacheRedis from "@likec4/icons/azure/cache-redis";
import AzureCognitiveSearch from "@likec4/icons/azure/cognitive-search";
import AzureContainerAppsEnvironments from "@likec4/icons/azure/container-apps-environments";
import AzureContainerRegistries from "@likec4/icons/azure/container-registries";
import AzureDataFactories from "@likec4/icons/azure/data-factories";
import AzureDdoSProtectionPlans from "@likec4/icons/azure/ddo-s-protection-plans";
import AzureEntraManagedIdentities from "@likec4/icons/azure/entra-managed-identities";
import AzureEventGridTopics from "@likec4/icons/azure/event-grid-topics";
import AzureEventHubs from "@likec4/icons/azure/event-hubs";
import AzureExpressRouteCircuits from "@likec4/icons/azure/express-route-circuits";
import AzureFirewalls from "@likec4/icons/azure/firewalls";
import AzureFrontDoorAndCdnProfiles from "@likec4/icons/azure/front-door-and-cdn-profiles";
import AzureFunctionApps from "@likec4/icons/azure/function-apps";
import AzureKeyVaults from "@likec4/icons/azure/key-vaults";
import AzureLogAnalyticsWorkspaces from "@likec4/icons/azure/log-analytics-workspaces";
import AzureMachineLearning from "@likec4/icons/azure/machine-learning";
import AzureMicrosoftDefenderForCloud from "@likec4/icons/azure/microsoft-defender-for-cloud";
import AzureMonitor from "@likec4/icons/azure/monitor";
import AzureNetworkSecurityGroups from "@likec4/icons/azure/network-security-groups";
import AzurePrivateEndpoints from "@likec4/icons/azure/private-endpoints";
import AzureStorageAccounts from "@likec4/icons/azure/storage-accounts";
import AzureVirtualNetworks from "@likec4/icons/azure/virtual-networks";
import GcpApigeeApiPlatform from "@likec4/icons/gcp/apigee-api-platform";
import GcpArtifactRegistry from "@likec4/icons/gcp/artifact-registry";
import GcpBigQuery from "@likec4/icons/gcp/big-query";
import GcpCloudArmor from "@likec4/icons/gcp/cloud-armor";
import GcpCloudAuditLogs from "@likec4/icons/gcp/cloud-audit-logs";
import GcpCloudFirewallRules from "@likec4/icons/gcp/cloud-firewall-rules";
import GcpCloudFunctions from "@likec4/icons/gcp/cloud-functions";
import GcpCloudInterconnect from "@likec4/icons/gcp/cloud-interconnect";
import GcpCloudLoadBalancing from "@likec4/icons/gcp/cloud-load-balancing";
import GcpCloudMonitoring from "@likec4/icons/gcp/cloud-monitoring";
import GcpCloudRun from "@likec4/icons/gcp/cloud-run";
import GcpCloudSql from "@likec4/icons/gcp/cloud-sql";
import GcpCloudStorage from "@likec4/icons/gcp/cloud-storage";
import GcpComputeEngine from "@likec4/icons/gcp/compute-engine";
import GcpConnectors from "@likec4/icons/gcp/connectors";
import GcpDataLossPreventionApi from "@likec4/icons/gcp/data-loss-prevention-api";
import GcpDataplex from "@likec4/icons/gcp/dataplex";
import GcpIdentityAndAccessManagement from "@likec4/icons/gcp/identity-and-access-management";
import GcpIdentityAwareProxy from "@likec4/icons/gcp/identity-aware-proxy";
import GcpIdentityPlatform from "@likec4/icons/gcp/identity-platform";
import GcpMemorystore from "@likec4/icons/gcp/memorystore";
import GcpPrivateServiceConnect from "@likec4/icons/gcp/private-service-connect";
import GcpPubSub from "@likec4/icons/gcp/pub-sub";
import GcpSecretManager from "@likec4/icons/gcp/secret-manager";
import GcpSecurityCommandCenter from "@likec4/icons/gcp/security-command-center";
import GcpTrace from "@likec4/icons/gcp/trace";
import GcpVertexAi from "@likec4/icons/gcp/vertex-ai";
import GcpVirtualPrivateCloud from "@likec4/icons/gcp/virtual-private-cloud";
import TechFastApi from "@likec4/icons/tech/fast-api";
import TechGithubActions from "@likec4/icons/tech/github-actions";
import TechNextjs from "@likec4/icons/tech/nextjs";
import TechOpenTelemetry from "@likec4/icons/tech/open-telemetry";
import TechPostgresql from "@likec4/icons/tech/postgresql";
import TechSap from "@likec4/icons/tech/sap";
import TechTerraform from "@likec4/icons/tech/terraform";

type Icon = (p: SVGProps<SVGSVGElement>) => ReactElement;

function fromIconify(key: keyof typeof iconify): Icon {
  const i = iconify[key];
  return (p) => <svg viewBox={`0 0 ${i.w} ${i.h}`} {...p} dangerouslySetInnerHTML={{ __html: i.body }} />;
}

const line = (body: string, color = "#334155"): Icon => (p) => (
  <svg viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={1.7} strokeLinecap="round" strokeLinejoin="round" {...p} dangerouslySetInnerHTML={{ __html: body }} />
);

export const ICONS: Record<string, Icon> = {
  "aws/api-gateway": AwsApiGateway as Icon,
  "aws/app-flow": AwsAppFlow as Icon,
  "aws/backup": AwsBackup as Icon,
  "aws/cloud-front": AwsCloudFront as Icon,
  "aws/cloud-trail": AwsCloudTrail as Icon,
  "aws/cloud-watch": AwsCloudWatch as Icon,
  "aws/direct-connect": AwsDirectConnect as Icon,
  "aws/elasti-cache": AwsElastiCache as Icon,
  "aws/elastic-container-registry": AwsElasticContainerRegistry as Icon,
  "aws/fargate": AwsFargate as Icon,
  "aws/glue": AwsGlue as Icon,
  "aws/iam-identity-center": AwsIamIdentityCenter as Icon,
  "aws/identity-and-access-management": AwsIdentityAndAccessManagement as Icon,
  "aws/io-t-core": AwsIoTCore as Icon,
  "aws/io-t-greengrass": AwsIoTGreengrass as Icon,
  "aws/kinesis": AwsKinesis as Icon,
  "aws/lambda": AwsLambda as Icon,
  "aws/macie": AwsMacie as Icon,
  "aws/network-firewall": AwsNetworkFirewall as Icon,
  "aws/open-search-service": AwsOpenSearchService as Icon,
  "aws/private-link": AwsPrivateLink as Icon,
  "aws/rds": AwsRds as Icon,
  "aws/redshift": AwsRedshift as Icon,
  "aws/sage-maker": AwsSageMaker as Icon,
  "aws/secrets-manager": AwsSecretsManager as Icon,
  "aws/security-hub": AwsSecurityHub as Icon,
  "aws/shield": AwsShield as Icon,
  "aws/simple-storage-service": AwsSimpleStorageService as Icon,
  "aws/virtual-private-cloud": AwsVirtualPrivateCloud as Icon,
  "aws/x-ray": AwsXRay as Icon,
  "azure/api-management-services": AzureApiManagementServices as Icon,
  "azure/application-insights": AzureApplicationInsights as Icon,
  "azure/azure-database-postgre-sql-server": AzureAzureDatabasePostgreSqlServer as Icon,
  "azure/azure-io-t-operations": AzureAzureIoTOperations as Icon,
  "azure/azure-open-ai": AzureAzureOpenAi as Icon,
  "azure/azure-purview-accounts": AzureAzurePurviewAccounts as Icon,
  "azure/azure-synapse-analytics": AzureAzureSynapseAnalytics as Icon,
  "azure/backup-vault": AzureBackupVault as Icon,
  "azure/cache-redis": AzureCacheRedis as Icon,
  "azure/cognitive-search": AzureCognitiveSearch as Icon,
  "azure/container-apps-environments": AzureContainerAppsEnvironments as Icon,
  "azure/container-registries": AzureContainerRegistries as Icon,
  "azure/data-factories": AzureDataFactories as Icon,
  "azure/ddo-s-protection-plans": AzureDdoSProtectionPlans as Icon,
  "azure/entra-managed-identities": AzureEntraManagedIdentities as Icon,
  "azure/event-grid-topics": AzureEventGridTopics as Icon,
  "azure/event-hubs": AzureEventHubs as Icon,
  "azure/express-route-circuits": AzureExpressRouteCircuits as Icon,
  "azure/firewalls": AzureFirewalls as Icon,
  "azure/front-door-and-cdn-profiles": AzureFrontDoorAndCdnProfiles as Icon,
  "azure/function-apps": AzureFunctionApps as Icon,
  "azure/key-vaults": AzureKeyVaults as Icon,
  "azure/log-analytics-workspaces": AzureLogAnalyticsWorkspaces as Icon,
  "azure/machine-learning": AzureMachineLearning as Icon,
  "azure/microsoft-defender-for-cloud": AzureMicrosoftDefenderForCloud as Icon,
  "azure/monitor": AzureMonitor as Icon,
  "azure/network-security-groups": AzureNetworkSecurityGroups as Icon,
  "azure/private-endpoints": AzurePrivateEndpoints as Icon,
  "azure/storage-accounts": AzureStorageAccounts as Icon,
  "azure/virtual-networks": AzureVirtualNetworks as Icon,
  "gcp/apigee-api-platform": GcpApigeeApiPlatform as Icon,
  "gcp/artifact-registry": GcpArtifactRegistry as Icon,
  "gcp/big-query": GcpBigQuery as Icon,
  "gcp/cloud-armor": GcpCloudArmor as Icon,
  "gcp/cloud-audit-logs": GcpCloudAuditLogs as Icon,
  "gcp/cloud-firewall-rules": GcpCloudFirewallRules as Icon,
  "gcp/cloud-functions": GcpCloudFunctions as Icon,
  "gcp/cloud-interconnect": GcpCloudInterconnect as Icon,
  "gcp/cloud-load-balancing": GcpCloudLoadBalancing as Icon,
  "gcp/cloud-monitoring": GcpCloudMonitoring as Icon,
  "gcp/cloud-run": GcpCloudRun as Icon,
  "gcp/cloud-sql": GcpCloudSql as Icon,
  "gcp/cloud-storage": GcpCloudStorage as Icon,
  "gcp/compute-engine": GcpComputeEngine as Icon,
  "gcp/connectors": GcpConnectors as Icon,
  "gcp/data-loss-prevention-api": GcpDataLossPreventionApi as Icon,
  "gcp/dataplex": GcpDataplex as Icon,
  "gcp/identity-and-access-management": GcpIdentityAndAccessManagement as Icon,
  "gcp/identity-aware-proxy": GcpIdentityAwareProxy as Icon,
  "gcp/identity-platform": GcpIdentityPlatform as Icon,
  "gcp/memorystore": GcpMemorystore as Icon,
  "gcp/private-service-connect": GcpPrivateServiceConnect as Icon,
  "gcp/pub-sub": GcpPubSub as Icon,
  "gcp/secret-manager": GcpSecretManager as Icon,
  "gcp/security-command-center": GcpSecurityCommandCenter as Icon,
  "gcp/trace": GcpTrace as Icon,
  "gcp/vertex-ai": GcpVertexAi as Icon,
  "gcp/virtual-private-cloud": GcpVirtualPrivateCloud as Icon,
  "tech/fast-api": TechFastApi as Icon,
  "tech/github-actions": TechGithubActions as Icon,
  "tech/nextjs": TechNextjs as Icon,
  "tech/open-telemetry": TechOpenTelemetry as Icon,
  "tech/postgresql": TechPostgresql as Icon,
  "tech/sap": TechSap as Icon,
  "tech/terraform": TechTerraform as Icon,
  "g/user": line(`<circle cx="12" cy="8" r="3.6"/><path d="M4.5 20c.8-3.8 3.8-5.8 7.5-5.8s6.7 2 7.5 5.8"/>`, "#475569"),
  "g/chart": line(`<path d="M4 20V4M4 20h16"/><path d="M8 16v-4M12 16V8M16 16v-6"/>`, "#334155"),
  "g/plc": line(`<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9h4M7 13h10M7 16h6"/><circle cx="16.5" cy="9" r="1.3"/>`, "#d97706"),
  "g/scada": line(`<rect x="3" y="4" width="18" height="12" rx="1.5"/><path d="M8 20h8M12 16v4M6 12l3-3 3 2 5-5"/>`, "#d97706"),
  "g/opc": line(`<circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M8.3 11l7.4-4M8.3 13l7.4 4"/>`, "#d97706"),
  "g/stream": line(`<path d="M3 8c3 0 3 3 6 3s3-3 6-3 3 3 6 3M3 15c3 0 3 3 6 3s3-3 6-3 3 3 6 3"/>`, "#d97706"),
  "g/db": line(`<ellipse cx="12" cy="6" rx="7" ry="2.8"/><path d="M5 6v12c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8V6M5 12c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8"/>`, "#334155"),
  "g/eye": line(`<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>`, "#334155"),
  "g/shield": line(`<path d="M12 3l7 3v5c0 4.6-3 8.3-7 10-4-1.7-7-5.4-7-10V6z"/><path d="M9 12l2 2 4-4"/>`, "#047857"),
  "g/doc": line(`<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>`, "#334155"),
  "g/agent": line(`<rect x="5" y="7" width="14" height="11" rx="3"/><path d="M12 3v4M9 12h.01M15 12h.01M9.5 15.5h5"/>`, "#7c3aed"),
  "g/list": line(`<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="5" cy="6" r="1"/><circle cx="5" cy="12" r="1"/><circle cx="5" cy="18" r="1"/>`, "#334155"),
  "g/sql": line(`<path d="M8 8l-4 4 4 4M16 8l4 4-4 4M13.5 6l-3 12"/>`, "#334155"),
  "g/check": line(`<circle cx="12" cy="12" r="8.5"/><path d="M8 12.5l2.7 2.7L16 10"/>`, "#7c3aed"),
  "g/box": line(`<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M4 7.5l8 4.5 8-4.5M12 12v9"/>`, "#334155"),
  "g/coin": line(`<circle cx="12" cy="12" r="8.5"/><path d="M14.5 9.2c-.5-.8-1.5-1.2-2.5-1.2-1.4 0-2.5.8-2.5 2s1.1 1.6 2.5 2 2.5.8 2.5 2-1.1 2-2.5 2c-1 0-2-.4-2.5-1.2M12 6.5V8M12 16v1.5"/>`, "#b45309"),
  "g/plug": line(`<path d="M9 3v5M15 3v5M7 8h10v3a5 5 0 0 1-10 0zM12 16v5"/>`, "#334155"),
  "g/graph": line(`<circle cx="12" cy="5" r="2.2"/><circle cx="5" cy="17" r="2.2"/><circle cx="19" cy="17" r="2.2"/><circle cx="12" cy="13" r="1.8"/><path d="M12 7.2v4M10.6 14.2l-4 1.8M13.4 14.2l4 1.8M6.7 15.5 10.5 6.7M17.3 15.5 13.5 6.7"/>`, "#6d28d9"),
  "g/pin": line(`<path d="M12 21s-6.5-6.1-6.5-11A6.5 6.5 0 0 1 18.5 10c0 4.9-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/>`, "#334155"),
  "x/aws-bedrock": fromIconify("aws-bedrock"),
  plc: line(`<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9h4M7 13h10M7 16h6"/><circle cx="16.5" cy="9" r="1.3"/>`, "#d97706"),
};

export function CloudIcon({ k, size = 30 }: { k: string; size?: number }) {
  const I = ICONS[k];
  return I ? <I width={size} height={size} aria-hidden /> : null;
}
