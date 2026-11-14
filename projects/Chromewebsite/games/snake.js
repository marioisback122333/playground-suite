/**
 * CYBER SNAKE 360: NEON ARENA
 * Smooth 360-degree fluid analog snake physics
 */
(() => {
  'use strict';

  class SnakeAudio {
    constructor() {
      this.ctx = null;
      this.init();
    }
    init() {
      try {
        const AC = window.AudioContext || window.webkitAudioContext;
        this.ctx = new AC();
      } catch (e) {}
    }
    ensure() {
      if (this.ctx && this.ctx.state === 'suspended') this.ctx.resume();
    }
    eat() {
      if (!this.ctx) return;
      try {
        const osc = this.ctx.createOscillator();
        const g = this.ctx.createGain();
        const now = this.ctx.currentTime;
        osc.type = 'sine';
        const notes = [523.25, 659.25, 783.99, 1046.5];
        const f = notes[Math.floor(Math.random() * notes.length)];
        osc.frequency.setValueAtTime(f, now);
        osc.frequency.exponentialRampToValueAtTime(f * 1.4, now + 0.08);
        g.gain.setValueAtTime(0.08, now);
        g.gain.linearRampToValueAtTime(0.01, now + 0.08);
        osc.connect(g);
        g.connect(this.ctx.destination);
        osc.start(now);
        osc.stop(now + 0.08);
      } catch (e) {}
    }
    boom() {
      if (!this.ctx) return;
      try {
        const dur = 0.4;
        const buf = this.ctx.createBuffer(1, this.ctx.sampleRate * dur, this.ctx.sampleRate);
        const d = buf.getChannelData(0);
        for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
        const n = this.ctx.createBufferSource();
        n.buffer = buf;
        const f = this.ctx.createBiquadFilter();
        f.type = 'lowpass';
        f.frequency.setValueAtTime(400, this.ctx.currentTime);
        f.frequency.linearRampToValueAtTime(30, this.ctx.currentTime + dur);
        const g = this.ctx.createGain();
        g.gain.setValueAtTime(0.35, this.ctx.currentTime);
        g.gain.linearRampToValueAtTime(0.01, this.ctx.currentTime + dur);
        n.connect(f);
        f.connect(g);
        g.connect(this.ctx.destination);
        n.start();
      } catch (e) {}
    }
  }

  const sfx = new SnakeAudio();

  class CyberSnakeGame {
    constructor() {
      this.canvas = document.getElementById('snakeCanvas');
      this.ctx = this.canvas.getContext('2d');
      this.state = 'MENU';

      this.score = 0;
      this.highScore = parseInt(localStorage.getItem('snake_high_score') || '0', 10);
      this.kills = 0;

      // Arena bounds
      this.arena = { width: 2400, height: 2400 };

      // Player Snake
      this.player = null;
      this.bots = [];
      this.foods = [];
      this.particles = [];

      this.mouse = { x: 0, y: 0, down: false };
      this.keys = {};

      this.initEvents();
      this.resize();
      this.updateRecords();

      this.lastTime = performance.now();
      requestAnimationFrame(this.loop.bind(this));
    }

    resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.width = window.innerWidth;
      this.height = window.innerHeight;
      this.canvas.width = Math.floor(this.width * dpr);
      this.canvas.height = Math.floor(this.height * dpr);
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    initEvents() {
      window.addEventListener('resize', () => this.resize());

      window.addEventListener('mousemove', (e) => {
        this.mouse.x = e.clientX;
        this.mouse.y = e.clientY;
      });
      window.addEventListener('mousedown', () => {
        sfx.ensure();
        this.mouse.down = true;
      });
      window.addEventListener('mouseup', () => {
        this.mouse.down = false;
      });

      // Touch
      window.addEventListener('touchmove', (e) => {
        if (e.touches[0]) {
          this.mouse.x = e.touches[0].clientX;
          this.mouse.y = e.touches[0].clientY;
        }
      }, { passive: true });
      window.addEventListener('touchstart', (e) => {
        sfx.ensure();
        this.mouse.down = true;
        if (e.touches[0]) {
          this.mouse.x = e.touches[0].clientX;
          this.mouse.y = e.touches[0].clientY;
        }
      }, { passive: true });
      window.addEventListener('touchend', () => {
        this.mouse.down = false;
      });

      window.addEventListener('keydown', (e) => {
        this.keys[e.key.toLowerCase()] = true;
        this.keys[e.code] = true;
        sfx.ensure();
        if (this.state === 'MENU' && (e.code === 'Space' || e.key === 'Enter')) this.start();
        if (this.state === 'GAMEOVER' && (e.code === 'Space' || e.key === 'Enter')) this.start();
      });
      window.addEventListener('keyup', (e) => {
        this.keys[e.key.toLowerCase()] = false;
        this.keys[e.code] = false;
      });

      document.getElementById('btn-snake-start').addEventListener('click', () => {
        sfx.ensure();
        this.start();
      });
      document.getElementById('btn-snake-restart').addEventListener('click', () => {
        sfx.ensure();
        this.start();
      });
    }

    updateRecords() {
      document.getElementById('snake-high-score').innerText = this.highScore.toLocaleString();
    }

    start() {
      sfx.ensure();
      this.state = 'PLAYING';
      this.score = 0;
      this.kills = 0;
      this.particles = [];

      this.player = new Snake(this.arena.width / 2, this.arena.height / 2, '#00ff88', '#00f3ff', false);

      // Spawn bots
      this.bots = [];
      for (let i = 0; i < 6; i++) {
        const bx = Math.random() * (this.arena.width - 200) + 100;
        const by = Math.random() * (this.arena.height - 200) + 100;
        this.bots.push(new Snake(bx, by, '#ff007f', '#ffe600', true));
      }

      // Spawn food orbs
      this.foods = [];
      for (let i = 0; i < 200; i++) {
        this.spawnFood();
      }

      document.getElementById('screen-snake-menu').classList.add('hidden');
      document.getElementById('screen-snake-gameover').classList.add('hidden');
      document.getElementById('snake-hud').classList.remove('hidden');
    }

    spawnFood(x, y, value = 1) {
      this.foods.push({
        x: x !== undefined ? x : Math.random() * (this.arena.width - 100) + 50,
        y: y !== undefined ? y : Math.random() * (this.arena.height - 100) + 50,
        radius: value > 1 ? 7 : 4,
        value: value,
        color: value > 2 ? '#ffe600' : (value > 1 ? '#00f3ff' : '#00ff88')
      });
    }

    loop(now) {
      const dt = Math.min((now - this.lastTime) / 1000, 0.1);
      this.lastTime = now;

      if (this.state === 'PLAYING') {
        this.update(dt);
      }
      this.render();
      requestAnimationFrame(this.loop.bind(this));
    }

    update(dt) {
      if (!this.player || !this.player.alive) return;

      // Player Steering
      let targetAngle = this.player.angle;
      if (this.keys['a'] || this.keys['arrowleft']) {
        targetAngle -= 3.5 * dt;
      } else if (this.keys['d'] || this.keys['arrowright']) {
        targetAngle += 3.5 * dt;
      } else {
        // Steer toward mouse position in world coordinates
        const camX = this.width / 2 - this.player.head.x;
        const camY = this.height / 2 - this.player.head.y;
        const worldMouseX = this.mouse.x - camX;
        const worldMouseY = this.mouse.y - camY;
        targetAngle = Math.atan2(worldMouseY - this.player.head.y, worldMouseX - this.player.head.x);
      }

      const wantBoost = this.mouse.down || this.keys[' '] || this.keys['space'];
      this.player.update(dt, targetAngle, wantBoost, this);

      // Arena boundary check for player
      if (this.player.head.x < 30 || this.player.head.x > this.arena.width - 30 ||
          this.player.head.y < 30 || this.player.head.y > this.arena.height - 30) {
        this.playerDie();
        return;
      }

      // Update Bots
      for (let i = this.bots.length - 1; i >= 0; i--) {
        const b = this.bots[i];
        b.updateAI(dt, this);
        if (!b.alive) {
          // Explode into food
          for (let seg of b.segments) {
            this.spawnFood(seg.x + (Math.random() - 0.5) * 10, seg.y + (Math.random() - 0.5) * 10, 3);
          }
          this.kills++;
          this.score += 800;
          this.bots.splice(i, 1);
          // Respawn another bot elsewhere
          const bx = Math.random() * (this.arena.width - 200) + 100;
          const by = Math.random() * (this.arena.height - 200) + 100;
          this.bots.push(new Snake(bx, by, '#ff007f', '#ffe600', true));
        }
      }

      // Check Player Collision with Bot bodies
      for (const b of this.bots) {
        for (let seg of b.segments.slice(4)) {
          if (Math.hypot(this.player.head.x - seg.x, this.player.head.y - seg.y) < this.player.radius + b.radius - 2) {
            this.playerDie();
            return;
          }
        }
        // Check if Bot head hits Player body!
        for (let seg of this.player.segments.slice(3)) {
          if (Math.hypot(b.head.x - seg.x, b.head.y - seg.y) < b.radius + this.player.radius - 2) {
            b.alive = false;
            sfx.boom();
            break;
          }
        }
      }

      // Check Food Collisions
      for (let i = this.foods.length - 1; i >= 0; i--) {
        const f = this.foods[i];
        if (Math.hypot(this.player.head.x - f.x, this.player.head.y - f.y) < this.player.radius + f.radius + 6) {
          sfx.eat();
          this.player.grow(f.value);
          this.score += f.value * 20;
          this.foods.splice(i, 1);
          this.spawnFood(); // replace food
          continue;
        }

        // Bots eat food
        for (const b of this.bots) {
          if (Math.hypot(b.head.x - f.x, b.head.y - f.y) < b.radius + f.radius) {
            b.grow(f.value);
            this.foods.splice(i, 1);
            this.spawnFood();
            break;
          }
        }
      }

      // Particles
      for (let i = this.particles.length - 1; i >= 0; i--) {
        const p = this.particles[i];
        p.x += p.vx * dt;
        p.y += p.vy * dt;
        p.life -= dt;
        if (p.life <= 0) this.particles.splice(i, 1);
      }

      this.updateHUD();
    }

    playerDie() {
      sfx.boom();
      this.player.alive = false;
      this.state = 'GAMEOVER';

      let isNew = false;
      if (this.score > this.highScore) {
        this.highScore = this.score;
        localStorage.setItem('snake_high_score', this.highScore);
        isNew = true;
      }

      document.getElementById('snake-new-record').classList.toggle('hidden', !isNew);
      document.getElementById('snake-final-score').innerText = this.score.toLocaleString();
      document.getElementById('snake-final-length').innerText = this.player.segments.length;
      document.getElementById('snake-final-kills').innerText = this.kills;
      document.getElementById('screen-snake-gameover').classList.remove('hidden');
    }

    updateHUD() {
      document.getElementById('snake-score-val').innerText = this.score.toLocaleString();
      document.getElementById('snake-length-val').innerText = this.player.segments.length;
      document.getElementById('snake-boost-val').innerText = `${Math.round(this.player.boostEnergy)}%`;
    }

    render() {
      this.ctx.clearRect(0, 0, this.width, this.height);

      let camX = 0;
      let camY = 0;
      if (this.player) {
        camX = this.width / 2 - this.player.head.x;
        camY = this.height / 2 - this.player.head.y;
      }

      this.ctx.save();
      this.ctx.translate(camX, camY);

      // Arena Grid Background
      const grid = 80;
      this.ctx.strokeStyle = 'rgba(0, 243, 255, 0.04)';
      this.ctx.lineWidth = 1;
      this.ctx.beginPath();
      for (let x = 0; x <= this.arena.width; x += grid) {
        this.ctx.moveTo(x, 0);
        this.ctx.lineTo(x, this.arena.height);
      }
      for (let y = 0; y <= this.arena.height; y += grid) {
        this.ctx.moveTo(0, y);
        this.ctx.lineTo(this.arena.width, y);
      }
      this.ctx.stroke();

      // Arena Outer Laser Border
      this.ctx.strokeStyle = '#ff0055';
      this.ctx.lineWidth = 6;
      this.ctx.shadowColor = '#ff0055';
      this.ctx.shadowBlur = 15;
      this.ctx.strokeRect(0, 0, this.arena.width, this.arena.height);
      this.ctx.shadowBlur = 0;

      // Render Food Orbs
      this.foods.forEach(f => {
        this.ctx.fillStyle = f.color;
        this.ctx.shadowColor = f.color;
        this.ctx.shadowBlur = 6;
        this.ctx.beginPath();
        this.ctx.arc(f.x, f.y, f.radius, 0, Math.PI * 2);
        this.ctx.fill();
      });
      this.ctx.shadowBlur = 0;

      // Render Bots
      this.bots.forEach(b => b.render(this.ctx));

      // Render Player
      if (this.player && this.player.alive) {
        this.player.render(this.ctx);
      }

      // Render Particles
      this.particles.forEach(p => {
        this.ctx.fillStyle = p.color;
        this.ctx.fillRect(p.x - 2, p.y - 2, 4, 4);
      });

      this.ctx.restore();
    }
  }

  class Snake {
    constructor(x, y, headColor, bodyColor, isBot = false) {
      this.head = { x: x, y: y };
      this.segments = [];
      this.radius = 9;
      this.angle = Math.random() * Math.PI * 2;
      this.baseSpeed = 160;
      this.headColor = headColor;
      this.bodyColor = bodyColor;
      this.isBot = isBot;
      this.alive = true;
      this.boostEnergy = 100;
      this.history = [];

      // Initial length
      for (let i = 0; i < 15; i++) {
        this.segments.push({ x: x - i * 6, y: y });
      }
    }

    grow(amount = 1) {
      for (let i = 0; i < amount * 2; i++) {
        const last = this.segments[this.segments.length - 1];
        this.segments.push({ x: last.x, y: last.y });
      }
    }

    update(dt, targetAngle, isBoosting, game) {
      // Smooth angle turn
      let diff = targetAngle - this.angle;
      while (diff < -Math.PI) diff += Math.PI * 2;
      while (diff > Math.PI) diff -= Math.PI * 2;
      this.angle += diff * Math.min(1.0, 7.5 * dt);

      let speed = this.baseSpeed;
      if (isBoosting && this.boostEnergy > 5 && this.segments.length > 8) {
        speed *= 2.0;
        this.boostEnergy = Math.max(0, this.boostEnergy - 30 * dt);
        if (Math.random() < 0.2) {
          this.segments.pop(); // Burns length for boost!
          game.particles.push({
            x: this.head.x - Math.cos(this.angle) * 12,
            y: this.head.y - Math.sin(this.angle) * 12,
            vx: -Math.cos(this.angle) * 60,
            vy: -Math.sin(this.angle) * 60,
            color: '#00f3ff',
            life: 0.3
          });
        }
      } else {
        this.boostEnergy = Math.min(100, this.boostEnergy + 15 * dt);
      }

      this.head.x += Math.cos(this.angle) * speed * dt;
      this.head.y += Math.sin(this.angle) * speed * dt;

      // Update segment chain
      let prev = this.head;
      const segDist = 6;
      for (let i = 0; i < this.segments.length; i++) {
        const seg = this.segments[i];
        const dx = prev.x - seg.x;
        const dy = prev.y - seg.y;
        const dist = Math.hypot(dx, dy);
        if (dist > segDist) {
          seg.x += (dx / dist) * (dist - segDist);
          seg.y += (dy / dist) * (dist - segDist);
        }
        prev = seg;
      }
    }

    updateAI(dt, game) {
      // Find nearest food
      let nearest = null;
      let minDist = 400;
      for (let f of game.foods) {
        const d = Math.hypot(f.x - this.head.x, f.y - this.head.y);
        if (d < minDist) {
          minDist = d;
          nearest = f;
        }
      }

      let targetAngle = this.angle;
      if (nearest) {
        targetAngle = Math.atan2(nearest.y - this.head.y, nearest.x - this.head.x);
      }

      // Avoid walls
      if (this.head.x < 150) targetAngle = 0;
      if (this.head.x > game.arena.width - 150) targetAngle = Math.PI;
      if (this.head.y < 150) targetAngle = Math.PI / 2;
      if (this.head.y > game.arena.height - 150) targetAngle = -Math.PI / 2;

      this.update(dt, targetAngle, false, game);
    }

    render(ctx) {
      // Body segments
      ctx.fillStyle = this.bodyColor;
      for (let i = this.segments.length - 1; i >= 0; i--) {
        const seg = this.segments[i];
        const r = Math.max(4, this.radius - (i / this.segments.length) * 3);
        ctx.beginPath();
        ctx.arc(seg.x, seg.y, r, 0, Math.PI * 2);
        ctx.fill();
      }

      // Head
      ctx.fillStyle = this.headColor;
      ctx.shadowColor = this.headColor;
      ctx.shadowBlur = 10;
      ctx.beginPath();
      ctx.arc(this.head.x, this.head.y, this.radius + 2, 0, Math.PI * 2);
      ctx.fill();

      // Glowing Eyes
      ctx.shadowBlur = 0;
      ctx.fillStyle = '#ffffff';
      const eyeOffset = 4;
      const ex1 = this.head.x + Math.cos(this.angle + 0.5) * eyeOffset;
      const ey1 = this.head.y + Math.sin(this.angle + 0.5) * eyeOffset;
      const ex2 = this.head.x + Math.cos(this.angle - 0.5) * eyeOffset;
      const ey2 = this.head.y + Math.sin(this.angle - 0.5) * eyeOffset;
      ctx.beginPath();
      ctx.arc(ex1, ey1, 2, 0, Math.PI * 2);
      ctx.arc(ex2, ey2, 2, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  window.addEventListener('DOMContentLoaded', () => {
    new CyberSnakeGame();
  });
})();
