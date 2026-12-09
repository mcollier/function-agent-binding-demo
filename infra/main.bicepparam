using 'main.bicep'

param environmentName =  'funcagentbinddev'

param location =  'eastus'

param principalId = readEnvironmentVariable('AZURE_PRINCIPAL_ID', '')

param principalType = 'User'

param tags = {
  Owner: 'mcollier'
}
