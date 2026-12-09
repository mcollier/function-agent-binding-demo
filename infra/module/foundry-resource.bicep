// ──────────────────────────────────────────────────────────────────────────────
// Module: AI Foundry — Account + Project + Model Deployment
// ──────────────────────────────────────────────────────────────────────────────
// Deploys an Azure AI Foundry account (Cognitive Services with project
// management), a project, and an initial model deployment.
// No AVM module exists for this new resource pattern — raw Bicep.
// ──────────────────────────────────────────────────────────────────────────────

@description('Name of the AI Foundry account (2–64 chars, alphanumeric + hyphens). Also used as the custom subdomain.')
@minLength(2)
@maxLength(64)
param aiFoundryName string

@description('Name of the AI Foundry project (2–64 chars).')
@minLength(2)
@maxLength(64)
param aiProjectName string

@description('Azure region for deployment.')
param location string = resourceGroup().location

@description('Resource tags.')
param tags object = {}

// ─── Model Deployment Parameters ────────────────────────────────────────────

@description('Name of the OpenAI model to deploy.')
param modelName string = 'gpt-4.1-mini'

@description('Model format identifier.')
param modelFormat string = 'OpenAI'

@description('Model version string.')
param modelVersion string = '2025-04-14'

@description('SKU name for the model deployment (e.g. GlobalStandard, Standard, ProvisionedManaged).')
param modelSkuName string = 'GlobalStandard'

@description('Deployment capacity in TPM units.')
param modelCapacity int = 1

@description('Resource ID of the Log Analytics workspace for Foundry account diagnostics.')
param logAnalyticsWorkspaceResourceId string

@description('Name of the Application Insights component (in this resource group) to connect to the Foundry account.')
param appInsightsName string

var modelDeployments = [
  {
    name: modelName
    format: modelFormat
    version: modelVersion
    skuName: modelSkuName
    capacity: modelCapacity
  }
]

// ─── AI Foundry Account ─────────────────────────────────────────────────────
resource aiFoundry 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: aiFoundryName
  location: location
  tags: tags
  kind: 'AIServices'
  identity: {
    type: 'SystemAssigned'
  }
  sku: {
    name: 'S0'
  }
  properties: {
    allowProjectManagement: true
    customSubDomainName: aiFoundryName
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
    networkAcls: {
      defaultAction: 'Allow'
    }
  }
}

// ─── AI Foundry Project (child of Account) ──────────────────────────────────
resource aiProject 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: aiFoundry
  name: aiProjectName
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  properties: {}
}

// ─── Model Deployment (child of Account) ────────────────────────────────────
// Serialize account child writes to avoid RequestConflict:
// https://github.com/Azure/azure-dev/issues/9398
@batchSize(1)
resource aiModelDeployments 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = [
  for deployment in modelDeployments: {
    parent: aiFoundry
    name: deployment.name
    dependsOn: [
      aiProject
    ]
    sku: {
      name: deployment.skuName
      capacity: deployment.capacity
    }
    properties: {
      model: {
        name: deployment.name
        format: deployment.format
        version: deployment.version
      }
    }
  }
]

// ─── Application Insights (tracing) + diagnostics ───────────────────────────

resource existingAppInsights 'Microsoft.Insights/components@2020-02-02' existing = {
  name: appInsightsName
}

resource appInsightsConnection 'Microsoft.CognitiveServices/accounts/connections@2025-06-01' = {
  parent: aiFoundry
  name: 'appinsights-connection'
  properties: {
    category: 'AppInsights'
    target: existingAppInsights.id
    authType: 'ApiKey'
    isSharedToAll: true
    credentials: {
      key: existingAppInsights.properties.ConnectionString
    }
    metadata: {
      ApiType: 'Azure'
      ResourceId: existingAppInsights.id
    }
  }
  dependsOn: [
    aiProject
  ]
}

// Route Foundry account logs and metrics to Log Analytics
resource foundryDiagnosticSettings 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  name: 'diag-to-law'
  scope: aiFoundry
  properties: {
    workspaceId: logAnalyticsWorkspaceResourceId
    logs: [
      {
        categoryGroup: 'allLogs'
        enabled: true
      }
    ]
    metrics: [
      {
        category: 'AllMetrics'
        enabled: true
      }
    ]
  }
}

// Lets the Foundry portal trace viewer read trace data
resource appInsightsMonitoringReaderRoleAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(existingAppInsights.id, aiProject.id, 'monitoring-reader')
  scope: existingAppInsights
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '43d0d8ad-25c7-4714-9337-8ba259a9fe05') // Monitoring Reader
    principalId: aiProject.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

// ─── Outputs ────────────────────────────────────────────────────────────────

@description('Resource ID of the AI Foundry account.')
output accountResourceId string = aiFoundry.id

@description('Name of the AI Foundry account.')
output accountName string = aiFoundry.name

@description('Primary endpoint URL of the AI Foundry account.')
output accountEndpoint string = aiFoundry.properties.endpoint

@description('Name of the AI Foundry project.')
output projectName string = aiProject.name

@description('Name of the model deployment.')
output deploymentName string = aiModelDeployments[0].name
