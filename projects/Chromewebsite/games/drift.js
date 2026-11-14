/**
 * CYBER DRIFT: HIGHWAY RUSH
 * Fast-paced neon highway dodger & drift simulator
 */
(() => {
  'use strict';

  class DriftAudio {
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
    engine(freq = 120) {
      if (!this.ctx) return;
      try {
        const osc = this.ctx.createOscillator();
        const g = this.ctx.createGain();
        const now = this.ctx.currentTime;
        osc.type = 'sawtooth';
        osc.frequency.setValueAtTime(freq, now);
        osc.frequency.linearRampToValueAtTime(freq * 1.1, now + 0.05);
        g.gain.setValueAtTime(0.04, now);
        g.gain.linearRampToValueAtTime(0.01, now + 0.05);
        osc.connect(g);
        g.connect(this.ctx.destination);
        osc.start(now);
        osc.stop(now + 0.05);
      } catch (e) {}
    }
    nitro() {
      if (!this.ctx) return;
      try {
        const osc = this.ctx.createOscillator();
        const g = this.ctx.createGain();
        const now = this.ctx.currentTime;
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(200, now);
        osc.frequency.exponentialRampToValueAtTime(800, now + 0.25);
        g.gain.setValueAtTime(0.12, now);
        g.gain.linearRampToValueAtTime(0.01, now + 0.25);
        osc.connect(g);
        g.connect(this.ctx.destination);
        osc.start(now);
        osc.stop(now + 0.25);
      } catch (e) {}
    }
    coin() {
      if (!this.ctx) return;
      try {
        const osc = this.ctx.createOscillator();
        const g = this.ctx.createGain();
        const now = this.ctx.currentTime;
        osc.type = 'sine';
        osc.frequency.setValueAtTime(880, now);
        osc.frequency.setValueAtTime(1320, now + 0.06);
        g.gain.setValueAtTime(0.12, now);
        g.gain.linearRampToValueAtTime(0.01, now + 0.12);
        osc.connect(g);
        g.connect(this.ctx.destination);
        osc.start(now);
        osc.stop(now + 0.12);
      } catch (e) {}
    }
    crash() {
      if (!this.ctx) return;
      try {
        const dur = 0.5;
        const buf = this.ctx.createBuffer(1, this.ctx.sampleRate * dur, this.ctx.sampleRate);
        const d = buf.getChannelData(0);
        for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
        const n = this.ctx.createBufferSource();
        n.buffer = buf;
        const f = this.ctx.createBiquadFilter();
        f.type = 'lowpass';
        f.frequency.setValueAtTime(500, this.ctx.currentTime);
        f.frequency.linearRampToValueAtTime(40, this.ctx.currentTime + dur);
        const g = this.ctx.createGain();
        g.gain.setValueAtTime(0.4, this.ctx.currentTime);
        g.gain.linearRampToValueAtTime(0.01, this.ctx.currentTime + dur);
        n.connect(f);
        f.connect(g);
        g.connect(this.ctx.destination);
        n.start();
      } catch (e) {}
    }
  }

  const sfx = new DriftAudio();

  class CyberDriftGame {
    constructor() {
      this.canvas = document.getElementById('driftCanvas');
      this.ctx = this.canvas.getContext('2d');
      this.state = 'MENU';

      this.score = 0;
      this.highScore = parseInt(localStorage.getItem('drift_high_score') || '0', 10);
      this.speed = 120;
      this.topSpeed = 120;
      this.nearMisses = 0;
      this.coins = 0;
      this.combo = 1.0;

      this.player = {
        x: 0,
        y: 0,
        width: 38,
        height: 64,
        vx: 0,
        angle: 0,
        nitro: 100,
        maxNitro: 100,
        isNitro: false,
        isDrifting: false,
        shield: false
      };

      this.roadWidth = 360;
      this.roadOffset = 0;
      this.traffic = [];
      this.pickups = [];
      this.particles = [];
      this.floatingTexts = [];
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
      this.roadWidth = Math.min(this.width * 0.85, 420);
      this.player.y = this.height - 130;
      if (this.state === 'MENU') {
        this.player.x = this.width / 2;
      }
    }

    initEvents() {
      window.addEventListener('resize', () => this.resize());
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

      document.getElementById('btn-drift-start').addEventListener('click', () => {
        sfx.ensure();
        this.start();
      });
      document.getElementById('btn-drift-restart').addEventListener('click', () => {
        sfx.ensure();
        this.start();
      });

      // Touch controls
      const btnLeft = document.getElementById('btn-steer-left');
      const btnRight = document.getElementById('btn-steer-right');
      const btnNitro = document.getElementById('btn-touch-nitro');

      const setupTouchBtn = (btn, key) => {
        btn.addEventListener('touchstart', (e) => { e.preventDefault(); sfx.ensure(); this.keys[key] = true; });
        btn.addEventListener('touchend', (e) => { e.preventDefault(); this.keys[key] = false; });
      };
      setupTouchBtn(btnLeft, 'arrowleft');
      setupTouchBtn(btnRight, 'arrowright');
      setupTouchBtn(btnNitro, 'space');

      if ('ontouchstart' in window || navigator.maxTouchPoints > 0) {
        document.getElementById('drift-touch').classList.remove('hidden');
      }
    }

    updateRecords() {
      document.getElementById('drift-high-score').innerText = this.highScore.toLocaleString();
    }

    start() {
      sfx.ensure();
      this.state = 'PLAYING';
      this.score = 0;
      this.speed = 120;
      this.topSpeed = 120;
      this.nearMisses = 0;
      this.coins = 0;
      this.combo = 1.0;
      this.traffic = [];
      this.pickups = [];
      this.particles = [];
      this.floatingTexts = [];

      this.player.x = this.width / 2;
      this.player.vx = 0;
      this.player.angle = 0;
      this.player.nitro = 100;
      this.player.isNitro = false;
      this.player.isDrifting = false;
      this.player.shield = false;

      document.getElementById('screen-drift-menu').classList.add('hidden');
      document.getElementById('screen-drift-gameover').classList.add('hidden');
      document.getElementById('drift-hud').classList.remove('hidden');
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
      // Steer Input
      let steer = 0;
      if (this.keys['a'] || this.keys['arrowleft']) steer -= 1;
      if (this.keys['d'] || this.keys['arrowright']) steer += 1;

      // Drift & Nitro
      const wantNitro = this.keys[' '] || this.keys['space'] || this.keys['w'] || this.keys['arrowup'];
      this.player.isDrifting = this.keys['shift'] || this.keys['s'] || this.keys['arrowdown'];

      if (wantNitro && this.player.nitro > 5) {
        this.player.isNitro = true;
        this.player.nitro = Math.max(0, this.player.nitro - 35 * dt);
        this.speed = Math.min(260, this.speed + 120 * dt);
        sfx.nitro();
      } else {
        this.player.isNitro = false;
        // Nitro slow recharge
        this.player.nitro = Math.min(100, this.player.nitro + 12 * dt);
        if (this.player.isDrifting) {
          this.speed = Math.max(80, this.speed - 50 * dt);
          this.combo = Math.min(4.0, this.combo + 0.5 * dt);
        } else {
          this.speed = Math.min(180, this.speed + 4 * dt);
          this.combo = Math.max(1.0, this.combo - 0.2 * dt);
        }
      }

      this.topSpeed = Math.max(this.topSpeed, Math.round(this.speed));

      // Steer physics
      const steerSpeed = (this.player.isDrifting ? 480 : 340) * (this.speed / 120);
      this.player.vx = steer * steerSpeed;
      this.player.x += this.player.vx * dt;

      // Road clamp
      const roadLeft = this.width / 2 - this.roadWidth / 2 + 25;
      const roadRight = this.width / 2 + this.roadWidth / 2 - 25;
      this.player.x = Math.max(roadLeft, Math.min(roadRight, this.player.x));

      // Visual car tilt
      const targetAngle = (this.player.vx / steerSpeed) * (this.player.isDrifting ? 0.35 : 0.18);
      this.player.angle += (targetAngle - this.player.angle) * 12 * dt;

      // Road scroll
      this.roadOffset = (this.roadOffset + this.speed * 4 * dt) % 80;
      this.score += Math.round(this.speed * dt * this.combo * 2);

      // Engine sound
      if (Math.random() < 0.25) sfx.engine(70 + (this.speed / 260) * 180);

      // Particle sparks on drift / nitro
      if (this.player.isDrifting || this.player.isNitro) {
        const color = this.player.isNitro ? '#ff007f' : '#ffe600';
        for (let i = 0; i < 2; i++) {
          this.particles.push({
            x: this.player.x + (Math.random() - 0.5) * 24,
            y: this.player.y + 30,
            vx: (Math.random() - 0.5) * 50,
            vy: Math.random() * 80 + 100,
            color: color,
            life: 0.25
          });
        }
      }

      // Traffic Spawning
      if (Math.random() < 0.035 * (this.speed / 100) && this.traffic.length < 8) {
        this.spawnTraffic();
      }

      // Pickups Spawning
      if (Math.random() < 0.015 && this.pickups.length < 4) {
        this.spawnPickup();
      }

      // Update Traffic
      const trafficRelSpeed = this.speed * 4;
      for (let i = this.traffic.length - 1; i >= 0; i--) {
        const t = this.traffic[i];
        t.y += (trafficRelSpeed - t.baseSpeed * 4) * dt;

        // Check Near Miss
        const dx = Math.abs(t.x - this.player.x);
        const dy = Math.abs(t.y - this.player.y);
        if (!t.nearMissed && dy < 60 && dx < 65 && dx > 38) {
          t.nearMissed = true;
          this.nearMisses++;
          this.combo = Math.min(5.0, this.combo + 0.5);
          this.score += 250;
          this.floatingTexts.push({ x: this.player.x, y: this.player.y - 30, text: `CLOSE CALL! +250 (x${this.combo.toFixed(1)})`, color: '#ffe600', life: 0.7 });
        }

        // Collision Check
        if (dx < (t.width + this.player.width) / 2 - 4 && dy < (t.height + this.player.height) / 2 - 6) {
          if (this.player.isNitro) {
            // Nitro destroys traffic!
            this.traffic.splice(i, 1);
            sfx.crash();
            this.score += 1000;
            this.floatingTexts.push({ x: t.x, y: t.y, text: 'TRAFFIC PURGED! +1000', color: '#ff007f', life: 0.8 });
            continue;
          } else if (this.player.shield) {
            this.player.shield = false;
            this.traffic.splice(i, 1);
            sfx.crash();
            this.floatingTexts.push({ x: this.player.x, y: this.player.y, text: 'SHIELD DEPLETED!', color: '#00ff88', life: 0.8 });
            continue;
          } else {
            this.gameOver();
            return;
          }
        }

        // Despawn off-screen
        if (t.y > this.height + 100 || t.y < -300) {
          this.traffic.splice(i, 1);
        }
      }

      // Update Pickups
      for (let i = this.pickups.length - 1; i >= 0; i--) {
        const p = this.pickups[i];
        p.y += trafficRelSpeed * dt;
        if (Math.hypot(p.x - this.player.x, p.y - this.player.y) < 36) {
          sfx.coin();
          if (p.type === 'coin') {
            this.coins++;
            this.score += 500;
            this.floatingTexts.push({ x: p.x, y: p.y, text: '+500 CREDITS', color: '#ffe600', life: 0.6 });
          } else if (p.type === 'nitro') {
            this.player.nitro = 100;
            this.floatingTexts.push({ x: p.x, y: p.y, text: 'NITRO RECHARGED!', color: '#ff007f', life: 0.6 });
          } else if (p.type === 'shield') {
            this.player.shield = true;
            this.floatingTexts.push({ x: p.x, y: p.y, text: 'BARRIER ACTIVE!', color: '#00ff88', life: 0.6 });
          }
          this.pickups.splice(i, 1);
          continue;
        }
        if (p.y > this.height + 50) this.pickups.splice(i, 1);
      }

      // Update Particles
      for (let i = this.particles.length - 1; i >= 0; i--) {
        const pt = this.particles[i];
        pt.x += pt.vx * dt;
        pt.y += pt.vy * dt;
        pt.life -= dt;
        if (pt.life <= 0) this.particles.splice(i, 1);
      }

      // Update Floating Texts
      for (let i = this.floatingTexts.length - 1; i >= 0; i--) {
        const ft = this.floatingTexts[i];
        ft.y -= 40 * dt;
        ft.life -= dt;
        if (ft.life <= 0) this.floatingTexts.splice(i, 1);
      }

      this.updateHUD();
    }

    spawnTraffic() {
      const roadLeft = this.width / 2 - this.roadWidth / 2 + 40;
      const roadRight = this.width / 2 + this.roadWidth / 2 - 40;
      const x = roadLeft + Math.random() * (roadRight - roadLeft);
      const types = [
        { type: 'sedan', width: 36, height: 62, color: '#00f3ff', baseSpeed: 70 },
        { type: 'truck', width: 44, height: 96, color: '#ff7700', baseSpeed: 45 },
        { type: 'cop', width: 38, height: 64, color: '#ff0055', baseSpeed: 95 }
      ];
      const model = types[Math.floor(Math.random() * types.length)];
      this.traffic.push({
        x: x,
        y: -120,
        ...model,
        nearMissed: false
      });
    }

    spawnPickup() {
      const roadLeft = this.width / 2 - this.roadWidth / 2 + 40;
      const roadRight = this.width / 2 + this.roadWidth / 2 - 40;
      const x = roadLeft + Math.random() * (roadRight - roadLeft);
      const r = Math.random();
      const type = r < 0.6 ? 'coin' : (r < 0.85 ? 'nitro' : 'shield');
      this.pickups.push({ x: x, y: -50, type: type });
    }

    updateHUD() {
      document.getElementById('drift-speed-val').innerText = Math.round(this.speed);
      document.getElementById('drift-combo-val').innerText = `COMBO x${this.combo.toFixed(1)}`;
      document.getElementById('drift-score-val').innerText = this.score.toLocaleString();
      document.getElementById('nitro-fill').style.width = this.player.nitro + '%';
      const shieldText = document.getElementById('drift-shield-text');
      shieldText.innerText = this.player.shield ? 'ACTIVE' : 'OFF';
      shieldText.style.color = this.player.shield ? '#00ff88' : '#8b9bb4';
    }

    gameOver() {
      sfx.crash();
      this.state = 'GAMEOVER';

      let isNewRecord = false;
      if (this.score > this.highScore) {
        this.highScore = this.score;
        localStorage.setItem('drift_high_score', this.highScore);
        isNewRecord = true;
      }

      document.getElementById('drift-new-record').classList.toggle('hidden', !isNewRecord);
      document.getElementById('drift-final-score').innerText = this.score.toLocaleString();
      document.getElementById('drift-final-speed').innerText = `${this.topSpeed} MPH`;
      document.getElementById('drift-final-nearmiss').innerText = this.nearMisses;
      document.getElementById('drift-final-coins').innerText = this.coins;
      document.getElementById('screen-drift-gameover').classList.remove('hidden');
    }

    render() {
      this.ctx.clearRect(0, 0, this.width, this.height);

      // Render Highway Road
      const roadLeft = this.width / 2 - this.roadWidth / 2;
      const roadRight = this.width / 2 + this.roadWidth / 2;

      // Asphalt
      this.ctx.fillStyle = '#0a0d1e';
      this.ctx.fillRect(roadLeft, 0, this.roadWidth, this.height);

      // Neon Curbs
      this.ctx.strokeStyle = '#00f3ff';
      this.ctx.lineWidth = 4;
      this.ctx.shadowColor = '#00f3ff';
      this.ctx.shadowBlur = 10;
      this.ctx.beginPath();
      this.ctx.moveTo(roadLeft, 0);
      this.ctx.lineTo(roadLeft, this.height);
      this.ctx.moveTo(roadRight, 0);
      this.ctx.lineTo(roadRight, this.height);
      this.ctx.stroke();

      // Dashed Lane Dividers
      this.ctx.strokeStyle = 'rgba(255, 255, 255, 0.2)';
      this.ctx.lineWidth = 3;
      this.ctx.setLineDash([30, 25]);
      this.ctx.lineDashOffset = -this.roadOffset;
      const lanes = 3;
      for (let i = 1; i < lanes; i++) {
        const lx = roadLeft + (this.roadWidth / lanes) * i;
        this.ctx.beginPath();
        this.ctx.moveTo(lx, 0);
        this.ctx.lineTo(lx, this.height);
        this.ctx.stroke();
      }
      this.ctx.setLineDash([]);
      this.ctx.shadowBlur = 0;

      // Render Pickups
      this.pickups.forEach(p => {
        this.ctx.save();
        this.ctx.translate(p.x, p.y);
        if (p.type === 'coin') {
          this.ctx.fillStyle = '#ffe600';
          this.ctx.shadowColor = '#ffe600';
          this.ctx.shadowBlur = 8;
          this.ctx.beginPath();
          this.ctx.arc(0, 0, 11, 0, Math.PI * 2);
          this.ctx.fill();
        } else if (p.type === 'nitro') {
          this.ctx.fillStyle = '#ff007f';
          this.ctx.shadowColor = '#ff007f';
          this.ctx.shadowBlur = 8;
          this.ctx.fillRect(-7, -11, 14, 22);
        } else if (p.type === 'shield') {
          this.ctx.strokeStyle = '#00ff88';
          this.ctx.lineWidth = 3;
          this.ctx.shadowColor = '#00ff88';
          this.ctx.shadowBlur = 8;
          this.ctx.beginPath();
          this.ctx.arc(0, 0, 13, 0, Math.PI * 2);
          this.ctx.stroke();
        }
        this.ctx.restore();
      });

      // Render Traffic
      this.traffic.forEach(t => {
        this.ctx.save();
        this.ctx.translate(t.x, t.y);
        this.ctx.fillStyle = t.color;
        this.ctx.shadowColor = t.color;
        this.ctx.shadowBlur = 6;
        this.ctx.fillRect(-t.width / 2, -t.height / 2, t.width, t.height);

        // Windshield
        this.ctx.fillStyle = '#050711';
        this.ctx.fillRect(-t.width / 2 + 4, -t.height / 2 + 10, t.width - 8, 12);
        this.ctx.restore();
      });

      // Render Player Vehicle
      this.ctx.save();
      this.ctx.translate(this.player.x, this.player.y);
      this.ctx.rotate(this.player.angle);

      // Nitro glow aura
      if (this.player.isNitro) {
        this.ctx.fillStyle = 'rgba(255, 0, 127, 0.3)';
        this.ctx.shadowColor = '#ff007f';
        this.ctx.shadowBlur = 20;
        this.ctx.fillRect(-this.player.width / 2 - 6, -this.player.height / 2 - 6, this.player.width + 12, this.player.height + 12);
      }

      // Shield Barrier Bubble
      if (this.player.shield) {
        this.ctx.strokeStyle = '#00ff88';
        this.ctx.lineWidth = 2.5;
        this.ctx.shadowColor = '#00ff88';
        this.ctx.shadowBlur = 12;
        this.ctx.beginPath();
        this.ctx.arc(0, 0, 36, 0, Math.PI * 2);
        this.ctx.stroke();
      }

      // Car Body
      this.ctx.fillStyle = '#00f3ff';
      this.ctx.shadowColor = '#00f3ff';
      this.ctx.shadowBlur = 10;
      this.ctx.fillRect(-this.player.width / 2, -this.player.height / 2, this.player.width, this.player.height);

      // Glass Cockpit
      this.ctx.fillStyle = '#060a18';
      this.ctx.fillRect(-this.player.width / 2 + 4, -this.player.height / 2 + 14, this.player.width - 8, 16);

      // Tail lights
      this.ctx.fillStyle = '#ff0055';
      this.ctx.shadowColor = '#ff0055';
      this.ctx.shadowBlur = 12;
      this.ctx.fillRect(-this.player.width / 2 + 3, this.player.height / 2 - 4, 8, 4);
      this.ctx.fillRect(this.player.width / 2 - 11, this.player.height / 2 - 4, 8, 4);

      this.ctx.restore();

      // Render Particles
      this.particles.forEach(p => {
        this.ctx.save();
        this.ctx.globalAlpha = p.life / 0.25;
        this.ctx.fillStyle = p.color;
        this.ctx.fillRect(p.x - 2, p.y - 2, 4, 4);
        this.ctx.restore();
      });

      // Render Floating Texts
      this.floatingTexts.forEach(ft => {
        this.ctx.save();
        this.ctx.font = '700 13px Orbitron';
        this.ctx.fillStyle = ft.color;
        this.ctx.textAlign = 'center';
        this.ctx.shadowColor = ft.color;
        this.ctx.shadowBlur = 6;
        this.ctx.fillText(ft.text, ft.x, ft.y);
        this.ctx.restore();
      });
    }
  }

  window.addEventListener('DOMContentLoaded', () => {
    new CyberDriftGame();
  });
})();
