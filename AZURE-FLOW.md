# Variables

- Set variables  in the azure cli 
```
az account set --subscription "Azure for Students"

$RG = "<Reistery Name>"
$LOCATION = "<Choose the Location>"

$PG_NAME = "<Preferred name for the PG>"
$PG_ADMIN = "<Prefered Name>"
$PG_DB = "<Prefered Name>"

$REDIS_NAME = "<Preferred Name>"
$ACR_NAME = "<Preferred Name>"
$AKS_NAME = "<Preferred Name>"

```

- Create A Resource Group
```
az group create `
  --name $RG `
  --location $LOCATION
```

# POSTGRES

- Set Password
```
$PG_PASSWORD_SECURE = Read-Host "PostgreSQL admin password" -AsSecureString
$PG_PASSWORD = [System.Net.NetworkCredential]::new("", $PG_PASSWORD_SECURE).Password
```


- List the POSTGRES SKU's
```
az postgres flexible-server list-skus `
  --location $LOCATION `
  --output table
```

- POSTGRES-Server Creation Command
```
$PG_SKU = "Standard_D2s_v5"

az postgres flexible-server create `
  --resource-group $RG `
  --name $PG_NAME `
  --location $LOCATION `
  --admin-user $PG_ADMIN `
  --admin-password $PG_PASSWORD `
  --version 16 `
  --tier GeneralPurpose `
  --sku-name $PG_SKU `
  --storage-size 32 `
  --public-access 0.0.0.0
```

- POSTGRES-DB Creation Command
```
az postgres flexible-server db create --resource-group $RG --server-name $PG_NAME --name $PG_DB
```

- Pg Bouncer Enabling Command
```
az postgres flexible-server parameter set --resource-group $RG --server-name $PG_NAME --name pgbouncer.enabled --value true
```

- Checking command is for pg bouncer really started
```
az postgres flexible-server parameter show --resource-group $RG --server-name $PG_NAME --name pgbouncer.enabled --output table
```

- PG Failover Command which will used to manage the pg request with replicas 
```
az postgres flexible-server update --resource-group $RG --name $PG_NAME --zonal-resiliency Enabled --allow-same-zone
```
- Verifying command to check is it enabled
```
az postgres flexible-server show --resource-group $RG --name $PG_NAME --query "{state:state,ha:highAvailability,standbyZone:standbyAvailabilityZone}" --output json
```

- Command to get the url of the db
```
$PG_HOST = az postgres flexible-server show --resource-group $RG --name $PG_NAME --query fullyQualifiedDomainName --output tsv

$PG_HOST
```

- Db Url Genration for th app 
```
$PG_HOST = "<Generated URl>"

$PG_PASSWORD_ENCODED = [uri]::EscapeDataString($PG_PASSWORD)

$DATABASE_URL = "postgresql+asyncpg://${PG_ADMIN}:${PG_PASSWORD_ENCODED}@${PG_HOST}:6432/${PG_DB}?ssl=require"
```

# Redis

- Redis cli extension installation 
```
az extension add --name redisenterprise --upgrade
```

- Redis Name Initialization
```
$REDIS_NAME = "<Enter the Name>"
```

- Redis Cludter Creation
```
az redisenterprise create --resource-group $RG --cluster-name $REDIS_NAME --location $LOCATION --sku Balanced_B1 --minimum-tls-version 1.2 --client-protocol Encrypted --access-keys-authentication Enabled --public-network-access Enabled --high-availability Enabled
```

- Redis Cluster Verification Command
```
az redisenterprise show --resource-group $RG --name $REDIS_NAME --query "{name:name,state:provisioningState,host:hostName,port:port,sslPort:sslPort}" --output table
```

- Redis URL Fetching
```
$REDIS_INFO = az redisenterprise show --resource-group $RG --name $REDIS_NAME --query "{host:hostName,sslPort:sslPort}" --output json

$REDIS_INFO
```

- Create A tls for Redis  Assign a port
```
$REDIS_HOST = "<Enter the URl>"

$REDIS_PORT = az redisenterprise show `
  --resource-group $RG `
  --name $REDIS_NAME `
  --query sslPort `
  --output tsv

$REDIS_PORT
```

- Get the Redis key to access
```
$REDIS_KEY = az redisenterprise database list-keys `
  --resource-group $RG `
  --cluster-name $REDIS_NAME `
  --query primaryKey `
  --output tsv
```

- Testing the Redis Connection
```
az redisenterprise test-connection `
  --resource-group $RG `
  --cluster-name $REDIS_NAME `
  --auth access-key `
  --access-key $REDIS_KEY
```

- Redis Key encoder y means we need to pass the special symbols in another formal also the app will direclty use the keys beacuse all the things are in the azure
- Ex: 
  - Original key:  abc+12/xyz==
  - Encoded key:   abc%2B12%2Fxyz%3D%3D
```
$REDIS_KEY_ENCODED = [uri]::EscapeDataString($REDIS_KEY)
$REDIS_URL = "rediss://:$REDIS_KEY_ENCODED@${REDIS_HOST}:10000/0"
```
# Kubernates for the Application 

- Container Registery ACR - Azure Container Registery 
```
$ACR_NAME = "<Enter urs>"

az acr create `
  --resource-group $RG `
  --name $ACR_NAME `
  --location $LOCATION `
  --sku Basic
```

- Creating AKS - AZURE Cloud Service
```
$AKS_NAME = "<Enter Urs>"

az aks create --resource-group $RG --name $AKS_NAME --location $LOCATION --node-count 1 --node-vm-size Standard_B2s_v2 --enable-managed-identity --attach-acr $ACR_NAME --generate-ssh-keys
```

- For managing the pods we use the kubectl so we need to allow the kuectl to access the pods
```
az aks get-credentials --resource-group $RG --name $AKS_NAME --overwrite-existing
```
- Ex- Usage:
  - kubectl get nodes
  - kubectl get pods
  - kubectl apply -f deployment.yaml

- Workspace Connection
```
kubectl create namespace url-shortener
kubectl config set-context --current --namespace=url-shortener
```

- Setting the url connection as the env variable in the kubernates 
```
kubectl create secret generic url-shortener-secrets --from-literal=DATABASE_URL="$DATABASE_URL" --from-literal=REDIS_URL="$REDIS_URL" --dry-run=client -o yaml | kubectl apply -f -
```

- Update the kubectl to access the names to get the image from the registery
```
az aks update --resource-group $RG --name $AKS_NAME --attach-acr $ACR_NAME
```

- TO watch the replicas 
```
kubectl get hpa --namespace url-shortener --watch
```

# Next Github secret Setting
- Get the json for the ci cd integration create the yml files with the ai
```
$SUBSCRIPTION_ID = az account show --query id --output tsv

az ad sp create-for-rbac --name urlshortener-github-deployer --role Contributor --scopes "/subscriptions/$SUBSCRIPTION_ID/resourceGroups/$RG" --sdk-auth
```

# After Deployement
- to get the external link 
```
kubectl get service url-shortener-service --namespace url-shortener --watch
```

- to store in a variable and get the full link 
```
$PUBLIC_IP = kubectl get service url-shortener-service --namespace url-shortener --output jsonpath="{.status.loadBalancer.ingress[0].ip}"
$APP_URL = "http://$PUBLIC_IP"
$APP_URL
```

- TO test the link 
```
Invoke-RestMethod "$APP_URL/healthz"
Invoke-RestMethod "$APP_URL/readyz"
```

# Seeding 10000 datas to the db 

- we implemented rate limiting so stop the ratelimiting for now 
```
kubectl set env deployment/url-shortener-api RATE_LIMIT_ENABLED=false --namespace url-shortener
kubectl rollout status deployment/url-shortener-api --namespace url-shortener
```

- We already have the load test file so use this script to seed 10000 rows 
```
uv run --extra dev python scripts/load_test.py --base-url http://135.13.181.184 --reads 0 --writes 10000 --concurrency 200
```

# Stopping Azure Resources

- Stop the application pods. Delete the HPA first so it does not recreate the API pods.
```
kubectl delete hpa url-shortener-api --namespace url-shortener
kubectl scale deployment url-shortener-api --namespace url-shortener --replicas=0
kubectl scale deployment url-shortener-worker --namespace url-shortener --replicas=0
kubectl get deployments,hpa,pods --namespace url-shortener
```

- Stop PostgreSQL compute temporarily. The server and its data remain available to start later.
```
$RG = "url-shortener-rg"
$PG_NAME = "urlshortener-pg-ci-1221"
az postgres flexible-server stop --resource-group $RG --name $PG_NAME
```

- Permanently delete PostgreSQL. This removes the server, database, PgBouncer endpoint, and stored data.
```
az postgres flexible-server delete --resource-group $RG --name $PG_NAME --yes
```

- Redis Enterprise does not have a temporary stop command. Permanently delete it only when the cache and its data are no longer needed.
```
$REDIS_NAME = "urlshortener-redis-ci-1221"
az config set extension.use_dynamic_install=yes_without_prompt
az config set extension.dynamic_install_allow_preview=true
az extension add --name redisenterprise --allow-preview true --upgrade
az redisenterprise delete --resource-group $RG --name $REDIS_NAME --yes
```

- Stop the complete AKS cluster, including the control plane and worker nodes. This preserves the Kubernetes cluster objects.
```
$AKS_NAME = "urlshortener-aks-ci"
az aks stop --resource-group $RG --name $AKS_NAME
az aks show --resource-group $RG --name $AKS_NAME --query "powerState.code" --output tsv
```

- Start AKS again later:
```
az aks start --resource-group $RG --name $AKS_NAME
```
