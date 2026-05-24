from flask import Flask, render_template_string, request, jsonify
import random
import threading
import time
import os
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Configurações do jogo
LARGURA, ALTURA = 600, 400
TAM_BLOCO = 20
FPS = 10

# Estado do jogo compartilhado
class Game:
    def __init__(self):
        self.lock = threading.Lock()
        self.pontuacao = 0
        self.game_over = False
        self.paused = False
        self.iniciado = False
        self.frutas_cores = [
            (255, 0, 0), (0, 255, 255), (255, 255, 0), (255, 0, 255),
            (255, 165, 0), (128, 0, 128), (0, 255, 128), (255, 105, 180),
            (255, 215, 0), (0, 191, 255), (144, 238, 144), (255, 99, 71),
        ]
        self.cor_fruta_atual = random.choice(self.frutas_cores)
        self.reset()

    def reset(self):
        with self.lock:
            self.x = LARGURA // 2
            self.y = ALTURA // 2
            self.dx = 0
            self.dy = 0
            self.corpo = [[self.x, self.y]]
            self.comprimento = 1
            self.pontuacao = 0
            self.game_over = False
            self.paused = False
            self.iniciado = False
            self.gerar_comida()
            self.cor_fruta_atual = random.choice(self.frutas_cores)
            self.last_update = time.time()

    def gerar_comida(self):
        self.comida_x = round(random.randrange(0, LARGURA - TAM_BLOCO) / float(TAM_BLOCO)) * float(TAM_BLOCO)
        self.comida_y = round(random.randrange(0, ALTURA - TAM_BLOCO) / float(TAM_BLOCO)) * float(TAM_BLOCO)
        while [self.comida_x, self.comida_y] in self.corpo:
            self.comida_x = round(random.randrange(0, LARGURA - TAM_BLOCO) / float(TAM_BLOCO)) * float(TAM_BLOCO)
            self.comida_y = round(random.randrange(0, ALTURA - TAM_BLOCO) / float(TAM_BLOCO)) * float(TAM_BLOCO)

    def handle_input(self, direction):
        with self.lock:
            if self.game_over:
                if direction == "RESTART":
                    self.reset()
                return

            if direction == "START" and not self.iniciado:
                self.dx = TAM_BLOCO
                self.dy = 0
                self.iniciado = True
                return

            if self.paused and direction == "PAUSE":
                self.paused = False
                return

            if direction == "PAUSE":
                self.paused = True
                return

            if not self.iniciado:
                return

            if direction == "UP" and self.dy == 0:
                self.dx, self.dy = 0, -TAM_BLOCO
            elif direction == "DOWN" and self.dy == 0:
                self.dx, self.dy = 0, TAM_BLOCO
            elif direction == "LEFT" and self.dx == 0:
                self.dx, self.dy = -TAM_BLOCO, 0
            elif direction == "RIGHT" and self.dx == 0:
                self.dx, self.dy = TAM_BLOCO, 0

    def update(self):
        with self.lock:
            if self.game_over or self.paused or not self.iniciado:
                return

            now = time.time()
            if now - self.last_update < (1.0 / FPS):
                return
            self.last_update = now

            self.x += self.dx
            self.y += self.dy

            if (self.x < 0 or self.x >= LARGURA or
                self.y < 0 or self.y >= ALTURA or
                [self.x, self.y] in self.corpo[:-1]):
                self.game_over = True
                return

            self.corpo.append([self.x, self.y])
            if len(self.corpo) > self.comprimento:
                del self.corpo[0]

            if self.x == self.comida_x and self.y == self.comida_y:
                self.comprimento += 1
                self.pontuacao += 10
                self.gerar_comida()
                nova_cor = random.choice(self.frutas_cores)
                while nova_cor == self.cor_fruta_atual:
                    nova_cor = random.choice(self.frutas_cores)
                self.cor_fruta_atual = nova_cor

    def get_state(self):
        with self.lock:
            return {
                'corpo': self.corpo.copy(),
                'comida_x': self.comida_x,
                'comida_y': self.comida_y,
                'cor_fruta': list(self.cor_fruta_atual),
                'pontuacao': self.pontuacao,
                'game_over': self.game_over,
                'iniciado': self.iniciado,
                'paused': self.paused,
            }

TEMPLATE = '''
<!DOCTYPE html>
<html lang="pt-BR">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
    <meta name="theme-color" content="#1a1a2e">
    <title>🐍 Jogo da Cobrinha</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
        body {
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
            min-height: 100vh; display: flex; flex-direction: column; align-items: center;
            justify-content: center; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            color: #fff; overflow: hidden;
        }
        .game-container {
            background: rgba(255, 255, 255, 0.05); border-radius: 20px; padding: 20px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3); backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.1); max-width: 95vw;
        }
        h1 {
            text-align: center; margin-bottom: 15px; font-size: clamp(1.5em, 4vw, 2.5em);
            background: linear-gradient(90deg, #00ff88, #00d4ff);
            -webkit-background-clip: text; -webkit-text-fill-color: transparent;
        }
        .info-bar {
            display: flex; justify-content: space-between; align-items: center;
            margin-bottom: 12px; padding: 8px 15px; background: rgba(0, 0, 0, 0.3);
            border-radius: 10px; font-size: clamp(0.8em, 2vw, 1em);
        }
        .score { font-weight: bold; color: #00ff88; }
        .high-score { color: #ffd700; }
        .status { padding: 3px 12px; border-radius: 20px; background: rgba(255, 255, 255, 0.1); font-size: 0.85em; }
        canvas {
            display: block; border-radius: 10px; box-shadow: 0 4px 15px rgba(0, 0, 0, 0.5);
            max-width: 100%; height: auto;
        }
        .controls { display: flex; justify-content: center; gap: 8px; margin-top: 15px; flex-wrap: wrap; }
        .btn {
            padding: 10px 20px; border: none; border-radius: 10px; font-size: 0.9em;
            font-weight: bold; cursor: pointer; transition: all 0.3s ease; text-transform: uppercase;
        }
        .btn:active { transform: scale(0.95); }
        .btn-start { background: linear-gradient(135deg, #00ff88, #00d4ff); color: #000; }
        .btn-pause { background: linear-gradient(135deg, #ffd700, #ffaa00); color: #000; }
        .btn-restart { background: linear-gradient(135deg, #ff6b6b, #ff8e53); color: #fff; }
        .touch-controls {
            display: grid; grid-template-columns: repeat(3, clamp(60px, 15vw, 80px));
            grid-template-rows: repeat(3, clamp(60px, 15vw, 80px)); gap: 6px;
            margin-top: 20px; justify-content: center;
        }
        .touch-btn {
            background: rgba(255, 255, 255, 0.1); border: 2px solid rgba(255, 255, 255, 0.2);
            border-radius: 12px; color: #fff; font-size: clamp(1.2em, 3vw, 1.8em);
            cursor: pointer; transition: all 0.2s ease; display: flex; align-items: center;
            justify-content: center; user-select: none; -webkit-user-select: none;
        }
        .touch-btn:active { background: rgba(255, 255, 255, 0.25); transform: scale(0.92); }
        .touch-btn.up { grid-column: 2; grid-row: 1; }
        .touch-btn.left { grid-column: 1; grid-row: 2; }
        .touch-btn.start-touch { grid-column: 2; grid-row: 2; font-size: clamp(0.9em, 2.5vw, 1em); }
        .touch-btn.right { grid-column: 3; grid-row: 2; }
        .touch-btn.down { grid-column: 2; grid-row: 3; }
        .instructions {
            margin-top: 15px; text-align: center; color: rgba(255, 255, 255, 0.5);
            font-size: clamp(0.7em, 2vw, 0.85em);
        }
        @media (max-width: 480px) {
            .game-container { padding: 12px; border-radius: 12px; }
            .info-bar { padding: 6px 10px; }
        }
    </style>
</head>
<body>
    <div class="game-container">
        <h1>🐍 Jogo da Cobrinha</h1>
        <div class="info-bar">
            <div class="score">Pontos: <span id="score">0</span></div>
            <div class="high-score">Recorde: <span id="highScore">0</span></div>
            <div class="status" id="status">Pronto</div>
        </div>
        <canvas id="gameCanvas" width="600" height="400"></canvas>
        <div class="controls">
            <button class="btn btn-start" id="btnStart">▶ Iniciar</button>
            <button class="btn btn-pause" id="btnPause">⏸ Pausar</button>
            <button class="btn btn-restart" id="btnRestart">🔄 Reiniciar</button>
        </div>
        <div class="touch-controls">
            <button class="touch-btn up" data-dir="UP">▲</button>
            <button class="touch-btn left" data-dir="LEFT">◀</button>
            <button class="touch-btn start-touch" id="btnStartTouch">🐍</button>
            <button class="touch-btn right" data-dir="RIGHT">▶</button>
            <button class="touch-btn down" data-dir="DOWN">▼</button>
        </div>
        <div class="instructions">Setas do teclado ou botões na tela</div>
    </div>
    <script>
        const canvas = document.getElementById('gameCanvas');
        const ctx = canvas.getContext('2d');
        const scoreEl = document.getElementById('score');
        const highScoreEl = document.getElementById('highScore');
        const statusEl = document.getElementById('status');
        let highScore = parseInt(localStorage.getItem('snakeHighScore') || '0');
        highScoreEl.textContent = highScore;
        let running = false, gameLoop = null, lastStateHash = '';
        let gameState = { corpo: [[300,200]], comida_x: 200, comida_y: 200, cor_fruta: [255,0,0], pontuacao: 0, game_over: false, iniciado: false, paused: false };

        function stateHash(s) { return JSON.stringify(s); }

        function drawGame() {
            ctx.fillStyle = '#0a0a14'; ctx.fillRect(0, 0, 600, 400);
            ctx.strokeStyle = 'rgba(255,255,255,0.03)'; ctx.lineWidth = 1;
            for (let i = 0; i < 600; i += 20) { ctx.beginPath(); ctx.moveTo(i,0); ctx.lineTo(i,400); ctx.stroke(); }
            for (let i = 0; i < 400; i += 20) { ctx.beginPath(); ctx.moveTo(0,i); ctx.lineTo(600,i); ctx.stroke(); }
            const [r, g, b] = gameState.cor_fruta;
            ctx.shadowColor = `rgb(${r},${g},${b})`; ctx.shadowBlur = 15;
            ctx.fillStyle = `rgb(${r},${g},${b})`;
            ctx.beginPath(); ctx.arc(gameState.comida_x+10, gameState.comida_y+10, 10, 0, Math.PI*2); ctx.fill();
            ctx.shadowBlur = 0;
            if (ctx.roundRect) {
                for (let i = 0; i < gameState.corpo.length; i++) {
                    const [cx, cy] = gameState.corpo[i];
                    const isHead = i === gameState.corpo.length - 1;
                    const intensity = 0.4 + (0.6 * (i / gameState.corpo.length));
                    ctx.fillStyle = isHead ? '#00ff88' : `rgba(0,${Math.floor(255*intensity)},${Math.floor(136*intensity)},0.9)`;
                    if (isHead) { ctx.shadowColor='#00ff88'; ctx.shadowBlur=10; }
                    ctx.beginPath(); ctx.roundRect(cx, cy, 20, 20, isHead?5:3); ctx.fill();
                    ctx.shadowBlur = 0;
                    if (isHead) { ctx.fillStyle='#000'; ctx.beginPath(); ctx.arc(cx+6,cy+8,2,0,Math.PI*2); ctx.arc(cx+14,cy+8,2,0,Math.PI*2); ctx.fill(); }
                }
            } else {
                for (let i = 0; i < gameState.corpo.length; i++) {
                    const [cx, cy] = gameState.corpo[i];
                    const isHead = i === gameState.corpo.length - 1;
                    ctx.fillStyle = isHead ? '#00ff88' : `rgba(0,${Math.floor(200)},${Math.floor(100)},0.9)`;
                    ctx.fillRect(cx, cy, 20, 20);
                    if (isHead) { ctx.fillStyle='#000'; ctx.fillRect(cx+4,cy+6,4,4); ctx.fillRect(cx+12,cy+6,4,4); }
                }
            }
            if (gameState.game_over) {
                ctx.fillStyle='rgba(0,0,0,0.7)'; ctx.fillRect(0,0,600,400);
                ctx.font='bold 48px Arial'; ctx.fillStyle='#ff6b6b'; ctx.textAlign='center';
                ctx.fillText('GAME OVER',300,180);
                ctx.font='24px Arial'; ctx.fillStyle='#fff';
                ctx.fillText(`Pontuação: ${gameState.pontuacao}`,300,230);
            }
            if (!gameState.iniciado && !gameState.game_over) {
                ctx.fillStyle='rgba(0,0,0,0.5)'; ctx.fillRect(0,0,600,400);
                ctx.font='bold 36px Arial'; ctx.fillStyle='#00ff88'; ctx.textAlign='center';
                ctx.fillText('🐍 COBRINHA',300,180);
                ctx.font='20px Arial'; ctx.fillStyle='#fff';
                ctx.fillText('Clique INICIAR para jogar',300,230);
            }
            if (gameState.paused && gameState.iniciado) {
                ctx.fillStyle='rgba(0,0,0,0.6)'; ctx.fillRect(0,0,600,400);
                ctx.font='bold 42px Arial'; ctx.fillStyle='#ffd700'; ctx.textAlign='center';
                ctx.fillText('⏸ PAUSADO',300,200);
            }
        }

        async function sendInput(direction) {
            try {
                await fetch('/input', { method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({direction}) });
                fetchGameState();
            } catch(e) { console.error('Erro input:', e); }
        }

        async function fetchGameState() {
            try {
                const response = await fetch('/state');
                const newState = await response.json();
                const newHash = stateHash(newState);
                if (newHash !== lastStateHash) {
                    gameState = newState;
                    lastStateHash = newHash;
                    scoreEl.textContent = gameState.pontuacao;
                    if (gameState.pontuacao > highScore) {
                        highScore = gameState.pontuacao;
                        highScoreEl.textContent = highScore;
                        localStorage.setItem('snakeHighScore', highScore);
                    }
                    if (gameState.game_over) { statusEl.textContent='Game Over'; statusEl.style.background='rgba(255,107,107,0.3)'; }
                    else if (gameState.paused) { statusEl.textContent='Pausado'; statusEl.style.background='rgba(255,215,0,0.3)'; }
                    else if (gameState.iniciado) { statusEl.textContent='Jogando'; statusEl.style.background='rgba(0,255,136,0.3)'; }
                    else { statusEl.textContent='Pronto'; statusEl.style.background='rgba(255,255,255,0.1)'; }
                }
                drawGame();
            } catch(e) { console.error('Erro state:', e); }
        }

        async function startGameLoop() {
            if (running) return;
            running = true;
            await sendInput('START');
            gameLoop = setInterval(fetchGameState, 80);
        }

        function stopGameLoop() { running = false; if (gameLoop) { clearInterval(gameLoop); gameLoop = null; } }

        document.getElementById('btnStart').addEventListener('click', startGameLoop);
        document.getElementById('btnPause').addEventListener('click', async () => { await sendInput('PAUSE'); fetchGameState(); });
        document.getElementById('btnRestart').addEventListener('click', async () => { stopGameLoop(); await sendInput('RESTART'); fetchGameState(); });
        document.getElementById('btnStartTouch').addEventListener('click', startGameLoop);
        document.querySelectorAll('.touch-btn[data-dir]').forEach(btn => { btn.addEventListener('click', () => sendInput(btn.dataset.dir)); });

        document.addEventListener('keydown', (e) => {
            const keyMap = {'ArrowUp':'UP','ArrowDown':'DOWN','ArrowLeft':'LEFT','ArrowRight':'RIGHT','w':'UP','s':'DOWN','a':'LEFT','d':'RIGHT'};
            if (keyMap[e.key]) { e.preventDefault(); sendInput(keyMap[e.key]); }
            if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); if (!running) startGameLoop(); }
            if (e.key === 'r' || e.key === 'R') { stopGameLoop(); sendInput('RESTART'); }
            if (e.key === 'p' || e.key === 'P') { sendInput('PAUSE'); }
        });

        drawGame(); fetchGameState();
    </script>
</body>
</html>
'''

game_instance = Game()

def run_game_loop():
    """Game loop puro sem pygame - usa apenas threading e time"""
    logger.info("Game loop iniciado")
    while True:
        game_instance.update()
        time.sleep(1.0 / (FPS * 2))

game_thread = threading.Thread(target=run_game_loop, daemon=True)
game_thread.start()

@app.route('/')
def index():
    return render_template_string(TEMPLATE)

@app.route('/input', methods=['POST'])
def handle_input():
    data = request.json
    direction = data.get('direction', '')
    game_instance.handle_input(direction)
    return jsonify({'status': 'ok'})

@app.route('/state')
def get_state():
    return jsonify(game_instance.get_state())

@app.route('/health')
def health():
    return jsonify({'status': 'healthy', 'game_running': game_thread.is_alive()})

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    host = os.environ.get('HOST', '0.0.0.0')
    debug = os.environ.get('DEBUG', 'false').lower() == 'true'
    logger.info(f"Iniciando servidor em http://localhost:{port}")
    app.run(host=host, port=port, debug=debug, use_reloader=False)
