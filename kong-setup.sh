#!/bin/sh
# Wait for Kong to be ready
until $(curl --output /dev/null --silent --head --fail http://localhost:8001); do
    printf '.'
    sleep 2
    echo "Waiting for Kong Admin API..."
done

# Create service via Admin API
curl -i -X POST \
  --url http://localhost:8001/services/ \
  --data 'name=langfuse-ollama-service' \
  --data 'url=http://app:2000'

# Create route for the service
curl -i -X POST \
  --url http://localhost:8001/services/langfuse-ollama-service/routes \
  --data 'paths[]=/chat' \
  --data 'methods[]=POST' 

# Enable ai-tracing plugin for the service (replace with actual plugin name if different)
curl -i -X POST \
  --url http://localhost:8001/services/langfuse-ollama-service/plugins \
  --data 'name=ai-tracing'
