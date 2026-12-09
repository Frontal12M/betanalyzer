# BetAnalyzer Pro

Plataforma de analisis de apuestas deportivas con datos en tiempo real.

Compara momios de todas las casas de apuestas, analiza probabilidades con IA y genera tickets inteligentes.

## Que hace

- **Partidos en vivo** — Scores en tiempo real de NBA, NFL, NHL y futbol (La Liga, Premier, Serie A, Champions, Liga MX)
- **Comparador de odds** — Momios reales de 150+ casas de apuestas (Playdoit, Caliente, Bet365, DraftKings, etc.)
- **Analisis con IA** — Calcula probabilidades reales y recomienda picks con nivel de confianza (alta/media/baja)
- **Generador de tickets** — Arma parlays inteligentes de 2-5 patas con alta probabilidad
- **Auto-refresh** — Se actualiza cada 30 segundos automaticamente

## Demo

https://apuestas.floresdevlab.com

## Tech Stack

- **Backend**: Python + Flask
- **Frontend**: HTML/CSS/JS (servido por Flask)
- **APIs**: The Odds API + API-Sports (NBA, NHL, NFL, Football)
- **Servidor**: AWS EC2 + Nginx + Gunicorn
- **Deploy**: GitHub → git pull → systemd restart

## Estructura

```
betanalyzer/
├── app.py                  # API Flask + sirve el frontend
├── config.py               # Configuracion y API keys
├── requirements.txt        # Dependencias Python
├── .env                    # API keys (NO se sube a GitHub)
├── .gitignore
├── templates/
│   └── index.html          # Pagina principal
└── static/
    ├── css/style.css       # Estilos
    └── js/app.js           # Logica del frontend
```

## Instalacion

### 1. Clonar el repo

```bash
git clone https://github.com/Frontal12M/betanalyzer.git
cd betanalyzer
```

### 2. Crear entorno virtual e instalar dependencias

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Configurar API keys

Crea un archivo `.env` en la raiz del proyecto:

```env
ODDS_API_KEY=tu_key_de_the_odds_api
FOOTBALL_API_KEY=tu_key_de_api_sports
FRONTEND_URL=*
PORT=5000
```

Obtener las keys:
- **The Odds API**: https://the-odds-api.com/#get-access (gratis: 500 req/mes)
- **API-Sports**: https://dashboard.api-football.com/register (gratis: 100 req/dia por deporte)

### 4. Correr en desarrollo

```bash
source venv/bin/activate
python app.py
```

Abre http://localhost:5000 en tu navegador.

### 5. Correr en produccion (AWS/VPS)

```bash
# Con gunicorn
gunicorn app:app --bind 0.0.0.0:5000 --workers 2

# O como servicio systemd (ver seccion de Deploy)
```

## Deploy en AWS EC2

### Configurar como servicio

```bash
sudo tee /etc/systemd/system/betanalyzer.service << 'EOF'
[Unit]
Description=BetAnalyzer Pro API
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/betanalyzer
Environment="PATH=/home/ubuntu/betanalyzer/venv/bin"
EnvironmentFile=/home/ubuntu/betanalyzer/.env
ExecStart=/home/ubuntu/betanalyzer/venv/bin/gunicorn app:app --bind 127.0.0.1:5000 --workers 2
Restart=always

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable betanalyzer
sudo systemctl start betanalyzer
```

### Configurar Nginx

```bash
sudo tee /etc/nginx/sites-available/betanalyzer << 'EOF'
server {
    listen 80;
    server_name api.floresdevlab.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF

sudo ln -s /etc/nginx/sites-available/betanalyzer /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

### Actualizar despues de cambios

```bash
cd /home/ubuntu/betanalyzer
git pull origin main
sudo systemctl restart betanalyzer
```

## API Endpoints

| Endpoint | Descripcion |
|----------|-------------|
| `GET /` | Frontend (pagina principal) |
| `GET /api/health` | Health check |
| `GET /api/live/all` | Partidos en vivo (NBA, NHL, NFL, futbol) |
| `GET /api/odds/{sport}` | Odds por deporte |
| `GET /api/odds/all` | Odds de todos los deportes |
| `GET /api/football/live` | Futbol en vivo |
| `GET /api/football/upcoming/{league}` | Proximos partidos por liga |
| `GET /api/football/standings/{league}` | Tabla de posiciones |
| `GET /api/analysis/{sport}` | Picks recomendados por IA |
| `GET /api/analysis/all` | Todos los picks |
| `GET /api/ticket/generate?legs=3` | Genera ticket parlay |

### Deportes disponibles

`nba`, `nfl`, `nhl`, `mlb`, `mls`, `ligamx`, `laliga`, `premier`, `seriea`, `bundesliga`, `champions`

### Ligas de futbol

`laliga`, `premier`, `seriea`, `bundesliga`, `ligue1`, `ligamx`, `champions`

## Limites de las APIs gratuitas

| API | Plan gratis | Plan de pago |
|-----|------------|-------------|
| The Odds API | 500 req/mes | $20 USD/mes = 10,000 req |
| API-Sports | 100 req/dia por deporte | $10 USD/mes = 7,500 req/dia |

## Hecho por

**FloresDevLab** — https://floresdevlab.com
