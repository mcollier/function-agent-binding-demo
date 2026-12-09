targetScope = 'subscription'

@minLength(1)
@maxLength(64)
@description('Name of the environment that can be used as part of naming resource convention')
param environmentName string

@minLength(1)
@maxLength(90)
@description('Name of the resource group to use or create')
param resourceGroupName string = 'rg-${environmentName}'

// Restricted locations to match list from
// https://learn.microsoft.com/en-us/azure/ai-foundry/openai/how-to/responses?tabs=python-key#region-availability
@minLength(1)
@description('Primary location for all resources')
@allowed([
  'australiaeast'
  'brazilsouth'
  'canadacentral'
  'canadaeast'
  'eastus'
  'eastus2'
  'francecentral'
  'germanywestcentral'
  'italynorth'
  'japaneast'
  'koreacentral'
  'northcentralus'
  'norwayeast'
  'polandcentral'
  'southafricanorth'
  'southcentralus'
  'southeastasia'
  'southindia'
  'spaincentral'
  'swedencentral'
  'switzerlandnorth'
  'uaenorth'
  'uksouth'
  'westus'
  'westus2'
  'westus3'
])
param location string

@description('Id of the user or app to assign application roles')
param principalId string

@description('Principal type of user or app')
param principalType string

@description('Resource tags applied to all resources.')
param tags object = {}

// ─── Microsoft Foundry Parameters ──────────────────────────────────────────────────

// @description('Azure region for the AI Foundry account. Defaults to the main location. Override to use a region with available model quota.')
// param foundryLocation string = location

@description('The name of the OpenAI model you want to deploy')
param modelName string = 'gpt-4.1-mini'

@description('The model format of the model you want to deploy. Example: OpenAI')
param modelFormat string = 'OpenAI'

@description('The version of the model you want to deploy. Example: 2024-11-20')
param modelVersion string = '2025-04-14'

@description('The SKU name for the model deployment. Example: GlobalStandard')
param modelSkuName string = 'GlobalStandard'

@description('The capacity of the model deployment in TPM.')
param modelCapacity int = 40

// ─── Variables ──────────────────────────────────────────────────────────────

var resourceToken = toLower(uniqueString(subscription().subscriptionId, resourceGroupName, environmentName))

// Load abbreviations
var abbrs = loadJsonContent('abbreviations.json')

// Resource names following Azure naming conventions
var foundryAccountName = '${abbrs.aiFoundryAccounts}-${resourceToken}'
var logAnalyticsWorkspaceName = '${abbrs.operationalInsightsWorkspaces}${resourceToken}'
var appInsightsName = '${abbrs.insightsComponents}${resourceToken}'
var storageAccountName = '${abbrs.storageStorageAccounts}${resourceToken}'

// ═════════════════════════════════════════════════════════════════════════════
// Resource Group
// ═════════════════════════════════════════════════════════════════════════════

resource rg 'Microsoft.Resources/resourceGroups@2024-03-01' = {
  name: resourceGroupName
  location: location
  tags: tags
}

output AZURE_RESOURCE_GROUP string = rg.name

// ═════════════════════════════════════════════════════════════════════════════
// Observability (Log Analytics + Application Insights)
// ═════════════════════════════════════════════════════════════════════════════

module logAnalytics 'br/public:avm/res/operational-insights/workspace:0.11.2' = {
  scope: rg
  params: {
    name: logAnalyticsWorkspaceName
    location: rg.location
    tags: tags
    skuName: 'PerGB2018'
    dataRetention: 30
  }
}

module appInsights 'br/public:avm/res/insights/component:0.6.0' = {
  scope: rg
  params: {
    name: appInsightsName
    location: rg.location
    tags: tags
    workspaceResourceId: logAnalytics.outputs.resourceId
    applicationType: 'web'
    kind: 'web'
  }
}

// ═════════════════════════════════════════════════════════════════════════════
// Storage Account (froyo order queues)
// ═════════════════════════════════════════════════════════════════════════════

module storageAccount 'br/public:avm/res/storage/storage-account:0.33.3' = {
  scope: rg
  params: {
    name: storageAccountName
    location: rg.location
    tags: tags
    skuName: 'Standard_LRS'
    kind: 'StorageV2'
    minimumTlsVersion: 'TLS1_2'
    allowBlobPublicAccess: false
    supportsHttpsTrafficOnly: true
    networkAcls: {
      defaultAction: 'Allow'
      bypass: 'AzureServices'
    }
    queueServices: {
      queues: [
        { name: 'froyo-orders' }
        { name: 'orders-ready' }
        { name: 'orders-review' }
      ]
    }
  }
}

// ═════════════════════════════════════════════════════════════════════════════
// Foundry Account + Project
// ═════════════════════════════════════════════════════════════════════════════

module foundryResource 'module/foundry-resource.bicep' = {
  scope: rg
  params:{
    aiFoundryName: foundryAccountName
    aiProjectName: 'foundry-project-${resourceToken}'
    location: rg.location
    tags: tags
    modelFormat: modelFormat
    modelName: modelName
    modelVersion: modelVersion
    modelSkuName: modelSkuName
    modelCapacity: modelCapacity
    // principalId: principalId
    // principalType: principalType
    logAnalyticsWorkspaceResourceId: logAnalytics.outputs.resourceId
    appInsightsName: appInsights.outputs.name
  }
}

output FOUNDRY_RESOURCE_ID string = foundryResource.outputs.accountResourceId
output FOUNDRY_ACCOUNT_NAME string = foundryResource.outputs.accountName
output FOUNDRY_PROJECT_NAME string = foundryResource.outputs.projectName
output FOUNDRY_PROJECT_ENDPOINT string = foundryResource.outputs. accountEndpoint
output FOUNDRY_DEPLOYMENT_NAME string = foundryResource.outputs.deploymentName
output APPLICATIONINSIGHTS_CONNECTION_STRING string = appInsights.outputs.connectionString
output APPLICATIONINSIGHTS_RESOURCE_ID string = appInsights.outputs.resourceId
output AZURE_STORAGE_ACCOUNT_NAME string = storageAccount.outputs.name
output AZURE_LOG_ANALYTICS_WORKSPACE_ID string = logAnalytics.outputs.logAnalyticsWorkspaceId
