# Flask and MongoDB on Kubernetes

A Flask app that saves data in MongoDB, running on Minikube.

- `app.py`, `requirements.txt`, `Dockerfile`: the Flask app
- `k8s/`: Kubernetes YAML files
- `tests/`: load generator for the autoscaling test

## Deploy on Minikube

You need Docker, Minikube and kubectl.

1. Start Minikube. The autoscaler needs metrics-server.

   ```bash
   minikube start --driver=docker --cpus=4 --memory=3500 --addons=metrics-server
   ```

2. Build the image and load it into Minikube.

   ```bash
   docker build -t flask-mongodb-app:1.0.0 .
   minikube image load flask-mongodb-app:1.0.0
   ```

3. Deploy everything and wait for the pods.

   ```bash
   kubectl apply -f k8s/
   kubectl -n flask-mongo get pods,svc,pvc,hpa
   ```

4. Get the URL. Keep this terminal open.

   ```bash
   minikube service flask-app -n flask-mongo --url
   ```

5. Test it in a second terminal, using the URL from step 4.

   ```bash
   curl <url>/
   curl -X POST -H "Content-Type: application/json" -d '{"sampleKey":"sampleValue"}' <url>/data
   curl <url>/data
   ```

To remove everything, run `minikube delete`.

## Build and push the image

```bash
docker login
docker build -t <username>/flask-mongodb-app:1.0.0 .
docker push <username>/flask-mongodb-app:1.0.0
```

Then change `image` in `k8s/07-flask-deployment.yaml` to `<username>/flask-mongodb-app:1.0.0`.

## MongoDB authentication

The usernames and passwords are in a Secret. Setting the root username and password turns on authentication in the `mongo` image. A small script creates a second user for Flask, which can only use `flask_db`. The passwords in this repository are for local use only.

## DNS resolution

Pod IPs change when pods restart, so pods connect to each other by Service name. Kubernetes runs a DNS server called CoreDNS, which gives every Service a name like this:

```
<service>.<namespace>.svc.cluster.local
```

Flask connects to MongoDB with this address, set in `k8s/07-flask-deployment.yaml`:

```
mongodb://mongodb.flask-mongo.svc.cluster.local:27017/
```

The MongoDB Service is headless, so its name gives the IP of the MongoDB pod directly. If the pod restarts with a new IP, the name still works.

## Resource requests and limits

- **Request:** the CPU and memory reserved for a pod. Kubernetes uses it to choose a node.
- **Limit:** the most a pod can use. Over the CPU limit it slows down. Over the memory limit it is restarted.

Both Flask and MongoDB use a request of 0.2 CPU and 250M, and a limit of 0.5 CPU and 500M. The autoscaler compares CPU usage with the request, so 70% means 0.14 CPU per pod.

## Design choices

| Choice | Why | Alternative |
|---|---|---|
| StatefulSet for MongoDB | Keeps the same pod name and storage | Deployment, which is better for apps without data |
| Headless Service for MongoDB | Only reachable inside the cluster | NodePort, which would expose the database |
| NodePort for Flask | Works on Minikube without extra setup | LoadBalancer, which needs `minikube tunnel` |
| `hostPath` volume | Simple, and keeps data after a restart | Dynamic volumes, which are better with many nodes |
| gunicorn | The Flask server is only for development | `flask run` |

I also made `/data` return 400 if the request is not a JSON object.

## Testing

### Database

| Test | Result |
|---|---|
| POST and then GET `/data` | Data is returned |
| Read without a login | `Command find requires authentication` |
| Wrong password | `Authentication failed.` |
| Delete the MongoDB pod | Worked again in about 7 seconds, data still there |
| Stop and start Minikube | Data still there |

### Autoscaling

```bash
kubectl apply -f tests/load-generator.yaml
kubectl -n flask-mongo get hpa --watch
kubectl delete -f tests/load-generator.yaml
```

| Time | Event | CPU | Replicas |
|---|---|---|---|
| 0:00 | Load started | 2% | 2 |
| About 1:00 | Scaled up | 104% | 3 |
| About 2:00 | Scaled up | 143% | 5 |
| 2:17 | Load stopped | | 5 |
| About 8:45 | Scaled down | 13% | 2 |

I also sent 2,000 POST requests with `hey`, 20 at a time. All 2,000 were saved and none failed.

### Issues found

- The autoscaler shows `<unknown>` for the first minute or two, until metrics-server has data.
- After stopping and starting Minikube, requests fail for about 30 seconds while DNS starts.
- Scaling down is slow because Kubernetes waits 5 minutes by default.
- Python 3.15 does not work with the required Flask version. The image uses Python 3.11.

## Why use a virtual environment

It keeps the packages of each project separate, so different projects can use different versions. It also keeps the system Python clean and makes the setup easy to repeat with `requirements.txt`.
