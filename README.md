# central on aws

panel: `http://<ec2 ip>:8000`

ssh: `ssh -i wm-key.pem ubuntu@<ec2 ip>`, then `cd watering_management_system`

logs: `docker logs -f watering_management_system-central-1`

admin console: `docker attach watering_management_system-central-1`

api_central: `http://<ec2 ip>:8080/docs`

front: `http://<ec2 ip>:3000` (http, not https)

registry: `https://<ec2 ip>:8443/stations/<WS_ID>` (self signed cert, in Postman turn off SSL certificate verification)

security group inbound: 22, 3000, 5000, 8000, 8080, 8443, 9092

# front

dev: `cd front && npm install && npm run dev`, then `http://localhost:3000`

it reads API_Central from `API_CENTRAL_URL` (default `http://localhost:8080`), so run `python3 API_Central.py 8080` in WM_Central first

docker: `docker compose up --build front api_central`

# lab

--- first station ---

terminal 1, monitor with its menu (1 register, 2 authenticate, 3 deregister, 4 wrong key)

`WS_ID=WS1 LOCATION=Park docker compose -p ws1 -f docker-compose.ws.yml run --rm --build --use-aliases monitor`

terminal 2, engine with its menu

`docker compose -p ws1 -f docker-compose.ws.yml run --rm --build --no-deps engine`

--- second station ---

monitor
`WS_ID=WS2 LOCATION=Garden docker compose -p ws2 -f docker-compose.ws.yml run --rm --build --use-aliases monitor`

engine
`docker compose -p ws2 -f docker-compose.ws.yml run --rm --build --no-deps engine`

--- field operators ---

`OPERATOR=OP1 docker compose -f docker-compose.fo.yml run --rm --build fo`

`OPERATOR=OP2 docker compose -f docker-compose.fo.yml run --rm --build fo`

field operator from the requests file

`docker compose -f docker-compose.fo.yml run --rm --build fo <ec2 ip>:9092 OP1 --file requests.txt`

requests.txt format: one watering per line, `<WS_ID> [seconds]`, default 10 seconds

--- weather office ---

`docker compose -f docker-compose.w.yml run --rm --build w`

cities come from `WM_W/cities.txt` (`WS1 Alicante` per line), change them at runtime from the menu, the file is updated on this pc

# all on one computer with docker

`docker compose up --build`

field operator: `docker compose run --rm fo kafka:19092 OP1 WS1`

engine menu: `docker attach watering_management_system-engine-1`

monitor menu (register first, then authenticate): `docker attach watering_management_system-monitor-1`

weather office menu: `docker attach watering_management_system-w-1`

registry: `https://localhost:8443`, api_central: `http://localhost:8080/docs`, front: `http://localhost:3000`

# with python

central
`python3 WM_Central.py 5000 localhost:9092`

registry
`python3 WM_Registry.py 8443` (needs cert.pem and key.pem, see WM_Registry/Dockerfile)

monitor
`python3 WM_WS_M.py 6001 localhost 5000 WS1 Park --registry https://localhost:8443`

weather office
`OPENWEATHER_KEY=... python3 WM_W.py http://localhost:8080`

engine
`python3 WM_WS_E.py localhost:9092 localhost 6001`

fo
`python3 WM_FO.py localhost:9092 OP1` (menu)
`python3 WM_FO.py localhost:9092 OP1 WS1 15`
`python3 WM_FO.py localhost:9092 OP1 --file requests.txt`
