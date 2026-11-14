/**
 * GALAXY INVADERS: CYBER SIEGE
 * Modern retro arcade space shooter
 */
(() => {
  'use strict';

  class InvaderAudio {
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
    laser() {
      if (!this.ctx) return;
      try {
        const osc = this.ctx.createOscillator();
        const g = this.ctx.createGain();
        const now = this.ctx.currentTime;
        osc.type = 'square';
        osc.frequency.setValueAtTime(800, now);
        osc.frequency.exponentialRampToValueAtTime(160, now + 0.08);
        g.gain.setValueAtTime(0.09, now);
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
        const dur = 0.22;
        const buf = this.ctx.createBuffer(1, this.ctx.sampleRate * dur, this.ctx.sampleRate);
        const d = buf.getChannelData(0);
        for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
        const n = this.ctx.createBufferSource();
        n.buffer = buf;
        const f = this.ctx.createBiquadFilter();
        f.type = 'lowpass';
        f.frequency.setValueAtTime(600, this.ctx.currentTime);
        f.frequency.linearRampToValueAtTime(50, this.ctx.currentTime + dur);
        const g = this.ctx.createGain();
        g.gain.setValueAtTime(0.25, this.ctx.currentTime);
        g.gain.linearRampToValueAtTime(0.01, this.ctx.currentTime + dur);
        n.connect(f);
        f.connect(g);
        g.connect(this.ctx.destination);
        n.start();
      } catch (e) {}
    }
    powerup() {
      if (!this.ctx) return;
      try {
        const osc = this.ctx.createOscillator();
        const g = this.ctx.createGain();
        const now = this.ctx.currentTime;
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(440, now);
        osc.frequency.linearRampToValueAtTime(880, now + 0.15);
        g.gain.setValueAtTime(0.15, now);
        g.gain.linearRampToValueAtTime(0.01, now + 0.15);
        osc.connect(g);
        g.connect(this.ctx.destination);
        osc.start(now);
        osc.stop(now + 0.15);
      } catch (e) {}
    }
  }

  const sfx = new InvaderAudio();

  class GalaxyInvadersGame {
    constructor() {
      this.canvas = document.getElementById('invadersCanvas');
      this.ctx = this.canvas.getContext('2d');
      this.state = 'MENU';

      this.score = 0;
      this.highScore = parseInt(localStorage.getItem('invaders_high_score') || '0', 10);
      this.wave = 1;
      this.lives = 3;
      this.kills = 0;

      this.player = {
        x: 0,
        y: 0,
        width: 36,
        height: 24,
        speed: 380,
        shootCooldown: 0,
        weapon: 'normal', // 'normal', 'spread', 'rapid'
        weaponTimer: 0,
        shield: false
      };

      this.invaders = [];
      this.bullets = [];
      this.alienBullets = [];
      this.powerups = [];
      this.particles = [];
      this.boss = null;

      this.formationDir = 1;
      this.formationStepDown = false;
      this.formationSpeed = 60;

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
      this.player.y = this.height - 70;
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

      // Mouse / Touch Aim & Shoot
      window.addEventListener('mousemove', (e) => {
        if (this.state === 'PLAYING') {
          this.player.x = Math.max(30, Math.min(this.width - 30, e.clientX));
        }
      });
      window.addEventListener('mousedown', () => {
        sfx.ensure();
        this.keys['space'] = true;
      });
      window.addEventListener('mouseup', () => {
        this.keys['space'] = false;
      });

      window.addEventListener('touchmove', (e) => {
        if (this.state === 'PLAYING' && e.touches[0]) {
          this.player.x = Math.max(30, Math.min(this.width - 30, e.touches[0].clientX));
        }
      }, { passive: true });
      window.addEventListener('touchstart', (e) => {
        sfx.ensure();
        this.keys['space'] = true;
        if (e.touches[0]) {
          this.player.x = Math.max(30, Math.min(this.width - 30, e.touches[0].clientX));
        }
      }, { passive: true });
      window.addEventListener('touchend', () => {
        this.keys['space'] = false;
      });

      document.getElementById('btn-invaders-start').addEventListener('click', () => {
        sfx.ensure();
        this.start();
      });
      document.getElementById('btn-invaders-restart').addEventListener('click', () => {
        sfx.ensure();
        this.start();
      });
    }

    updateRecords() {
      document.getElementById('invaders-high-score').innerText = this.highScore.toLocaleString();
    }

    start() {
      sfx.ensure();
      this.state = 'PLAYING';
      this.score = 0;
      this.wave = 1;
      this.lives = 3;
      this.kills = 0;
      this.bullets = [];
      this.alienBullets = [];
      this.powerups = [];
      this.particles = [];
      this.boss = null;

      this.player.x = this.width / 2;
      this.player.weapon = 'normal';
      this.player.shield = false;

      this.spawnWave();

      document.getElementById('screen-invaders-menu').classList.add('hidden');
      document.getElementById('screen-invaders-gameover').classList.add('hidden');
      document.getElementById('invaders-hud').classList.remove('hidden');
    }

    spawnWave() {
      this.invaders = [];
      this.alienBullets = [];

      // Boss Wave every 3rd wave
      if (this.wave % 3 === 0) {
        this.boss = {
          x: this.width / 2,
          y: 120,
          width: 140,
          height: 60,
          hp: 250 + this.wave * 120,
          maxHp: 250 + this.wave * 120,
          vx: 120,
          shootTimer: 0
        };
        return;
      }

      this.boss = null;
      const rows = 4;
      const cols = Math.min(8, Math.floor(this.width / 70));
      const startX = (this.width - cols * 60) / 2;
      const startY = 110;

      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const type = r === 0 ? 'elite' : (r <= 2 ? 'medium' : 'basic');
          this.invaders.push({
            x: startX + c * 60,
            y: startY + r * 46,
            width: 28,
            height: 22,
            type: type,
            color: type === 'elite' ? '#ff007f' : (type === 'medium' ? '#ffe600' : '#00f3ff'),
            hp: type === 'elite' ? 2 : 1
          });
        }
      }
      this.formationSpeed = 50 + this.wave * 10;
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
      // Player Movement
      let mx = 0;
      if (this.keys['a'] || this.keys['arrowleft']) mx -= 1;
      if (this.keys['d'] || this.keys['arrowright']) mx += 1;
      this.player.x += mx * this.player.speed * dt;
      this.player.x = Math.max(30, Math.min(this.width - 30, this.player.x));

      // Player Firing
      this.player.shootCooldown -= dt;
      if (this.player.weaponTimer > 0) {
        this.player.weaponTimer -= dt;
        if (this.player.weaponTimer <= 0) this.player.weapon = 'normal';
      }

      const wantShoot = this.keys[' '] || this.keys['space'];
      const fireInterval = this.player.weapon === 'rapid' ? 0.12 : 0.25;

      if (wantShoot && this.player.shootCooldown <= 0) {
        this.player.shootCooldown = fireInterval;
        sfx.laser();

        if (this.player.weapon === 'spread') {
          this.bullets.push({ x: this.player.x, y: this.player.y - 14, vx: 0, vy: -600, color: '#ffe600' });
          this.bullets.push({ x: this.player.x - 10, y: this.player.y - 12, vx: -120, vy: -580, color: '#ffe600' });
          this.bullets.push({ x: this.player.x + 10, y: this.player.y - 12, vx: 120, vy: -580, color: '#ffe600' });
        } else {
          this.bullets.push({ x: this.player.x, y: this.player.y - 14, vx: 0, vy: -620, color: '#00f3ff' });
        }
      }

      // Update Bullets
      for (let i = this.bullets.length - 1; i >= 0; i--) {
        const b = this.bullets[i];
        b.x += b.vx * dt;
        b.y += b.vy * dt;

        if (b.y < -20) {
          this.bullets.splice(i, 1);
          continue;
        }

        // Bullet vs Boss
        if (this.boss) {
          if (Math.abs(b.x - this.boss.x) < this.boss.width / 2 && Math.abs(b.y - this.boss.y) < this.boss.height / 2) {
            this.boss.hp -= 10;
            this.bullets.splice(i, 1);
            sfx.boom();
            this.spawnDebris(b.x, b.y, '#ff007f', 4);
            if (this.boss.hp <= 0) {
              sfx.boom();
              this.score += 5000;
              this.wave++;
              this.spawnWave();
            }
            continue;
          }
        }

        // Bullet vs Invaders
        for (let j = this.invaders.length - 1; j >= 0; j--) {
          const inv = this.invaders[j];
          if (Math.abs(b.x - inv.x) < inv.width / 2 + 3 && Math.abs(b.y - inv.y) < inv.height / 2 + 3) {
            inv.hp--;
            this.bullets.splice(i, 1);
            if (inv.hp <= 0) {
              sfx.boom();
              this.kills++;
              this.score += inv.type === 'elite' ? 150 : 80;
              this.spawnDebris(inv.x, inv.y, inv.color, 8);

              // Chance of Powerup
              if (Math.random() < 0.14) {
                const types = ['spread', 'rapid', 'shield'];
                this.powerups.push({
                  x: inv.x,
                  y: inv.y,
                  type: types[Math.floor(Math.random() * types.length)],
                  vy: 140
                });
              }

              this.invaders.splice(j, 1);
            }
            break;
          }
        }
      }

      // Update Boss
      if (this.boss) {
        this.boss.x += this.boss.vx * dt;
        if (this.boss.x < 100 || this.boss.x > this.width - 100) {
          this.boss.vx *= -1;
        }
        this.boss.shootTimer += dt;
        if (this.boss.shootTimer > 0.45) {
          this.boss.shootTimer = 0;
          this.alienBullets.push({ x: this.boss.x - 30, y: this.boss.y + 20, vy: 260 });
          this.alienBullets.push({ x: this.boss.x + 30, y: this.boss.y + 20, vy: 260 });
        }
      }

      // Update Invader Formations
      let hitEdge = false;
      for (let inv of this.invaders) {
        inv.x += this.formationDir * this.formationSpeed * dt;
        if (inv.x > this.width - 40 || inv.x < 40) hitEdge = true;

        // Random alien shooting
        if (Math.random() < 0.0025 * (1 + this.wave * 0.2)) {
          this.alienBullets.push({ x: inv.x, y: inv.y + 12, vy: 240 + this.wave * 20 });
        }

        // Alien reaches bottom
        if (inv.y > this.height - 110) {
          this.loseLife();
          return;
        }
      }

      if (hitEdge) {
        this.formationDir *= -1;
        for (let inv of this.invaders) inv.y += 18;
      }

      // Wave Cleared
      if (this.invaders.length === 0 && !this.boss) {
        this.wave++;
        this.score += 1000;
        this.spawnWave();
      }

      // Update Alien Bullets
      for (let i = this.alienBullets.length - 1; i >= 0; i--) {
        const ab = this.alienBullets[i];
        ab.y += ab.vy * dt;

        if (ab.y > this.height + 20) {
          this.alienBullets.splice(i, 1);
          continue;
        }

        // Hit player
        if (Math.abs(ab.x - this.player.x) < this.player.width / 2 + 2 &&
            Math.abs(ab.y - this.player.y) < this.player.height / 2 + 2) {
          this.alienBullets.splice(i, 1);
          if (this.player.shield) {
            this.player.shield = false;
            sfx.boom();
          } else {
            this.loseLife();
            return;
          }
        }
      }

      // Update Powerups
      for (let i = this.powerups.length - 1; i >= 0; i--) {
        const p = this.powerups[i];
        p.y += p.vy * dt;

        if (Math.hypot(p.x - this.player.x, p.y - this.player.y) < 28) {
          sfx.powerup();
          if (p.type === 'spread') {
            this.player.weapon = 'spread';
            this.player.weaponTimer = 10;
          } else if (p.type === 'rapid') {
            this.player.weapon = 'rapid';
            this.player.weaponTimer = 10;
          } else if (p.type === 'shield') {
            this.player.shield = true;
          }
          this.powerups.splice(i, 1);
          continue;
        }

        if (p.y > this.height + 20) this.powerups.splice(i, 1);
      }

      // Particles
      for (let i = this.particles.length - 1; i >= 0; i--) {
        const pt = this.particles[i];
        pt.x += pt.vx * dt;
        pt.y += pt.vy * dt;
        pt.life -= dt;
        if (pt.life <= 0) this.particles.splice(i, 1);
      }

      this.updateHUD();
    }

    loseLife() {
      sfx.boom();
      this.lives--;
      this.spawnDebris(this.player.x, this.player.y, '#ff007f', 15);
      if (this.lives <= 0) {
        this.gameOver();
      } else {
        this.player.x = this.width / 2;
        this.bullets = [];
        this.alienBullets = [];
      }
    }

    spawnDebris(x, y, color, count = 8) {
      for (let i = 0; i < count; i++) {
        const a = Math.random() * Math.PI * 2;
        const spd = Math.random() * 120 + 30;
        this.particles.push({
          x: x,
          y: y,
          vx: Math.cos(a) * spd,
          vy: Math.sin(a) * spd,
          color: color,
          life: 0.35
        });
      }
    }

    gameOver() {
      this.state = 'GAMEOVER';
      let isNew = false;
      if (this.score > this.highScore) {
        this.highScore = this.score;
        localStorage.setItem('invaders_high_score', this.highScore);
        isNew = true;
      }
      document.getElementById('invaders-new-record').classList.toggle('hidden', !isNew);
      document.getElementById('invaders-final-score').innerText = this.score.toLocaleString();
      document.getElementById('invaders-final-waves').innerText = this.wave;
      document.getElementById('invaders-final-kills').innerText = this.kills;
      document.getElementById('screen-invaders-gameover').classList.remove('hidden');
    }

    updateHUD() {
      document.getElementById('invaders-score-val').innerText = this.score.toLocaleString();
      document.getElementById('invaders-wave-val').innerText = `WAVE ${this.wave}`;
      document.getElementById('invaders-lives-val').innerText = '❤️'.repeat(Math.max(0, this.lives));
    }

    render() {
      this.ctx.clearRect(0, 0, this.width, this.height);

      // Render Player Ship
      this.ctx.save();
      this.ctx.translate(this.player.x, this.player.y);

      if (this.player.shield) {
        this.ctx.strokeStyle = '#00ff88';
        this.ctx.lineWidth = 2;
        this.ctx.shadowColor = '#00ff88';
        this.ctx.shadowBlur = 10;
        this.ctx.beginPath();
        this.ctx.arc(0, 0, 24, 0, Math.PI * 2);
        this.ctx.stroke();
      }

      this.ctx.fillStyle = '#00f3ff';
      this.ctx.shadowColor = '#00f3ff';
      this.ctx.shadowBlur = 8;
      this.ctx.beginPath();
      this.ctx.moveTo(0, -14);
      this.ctx.lineTo(16, 12);
      this.ctx.lineTo(0, 6);
      this.ctx.lineTo(-16, 12);
      this.ctx.closePath();
      this.ctx.fill();
      this.ctx.restore();

      // Render Invaders
      this.invaders.forEach(inv => {
        this.ctx.save();
        this.ctx.translate(inv.x, inv.y);
        this.ctx.fillStyle = inv.color;
        this.ctx.shadowColor = inv.color;
        this.ctx.shadowBlur = 6;
        this.ctx.fillRect(-inv.width / 2, -inv.height / 2, inv.width, inv.height);
        this.ctx.restore();
      });

      // Render Boss if active
      if (this.boss) {
        this.ctx.save();
        this.ctx.translate(this.boss.x, this.boss.y);
        this.ctx.fillStyle = '#ff003c';
        this.ctx.shadowColor = '#ff003c';
        this.ctx.shadowBlur = 15;
        this.ctx.fillRect(-this.boss.width / 2, -this.boss.height / 2, this.boss.width, this.boss.height);

        // Health bar
        this.ctx.fillStyle = '#00ff88';
        const hpPercent = this.boss.hp / this.boss.maxHp;
        this.ctx.fillRect(-this.boss.width / 2, -this.boss.height / 2 - 12, this.boss.width * hpPercent, 6);
        this.ctx.restore();
      }

      // Render Bullets
      this.bullets.forEach(b => {
        this.ctx.fillStyle = b.color;
        this.ctx.shadowColor = b.color;
        this.ctx.shadowBlur = 6;
        this.ctx.fillRect(b.x - 2, b.y - 6, 4, 12);
      });

      // Render Alien Bullets
      this.alienBullets.forEach(ab => {
        this.ctx.fillStyle = '#ff0055';
        this.ctx.shadowColor = '#ff0055';
        this.ctx.shadowBlur = 6;
        this.ctx.fillRect(ab.x - 2, ab.y - 4, 4, 8);
      });

      // Render Powerups
      this.powerups.forEach(p => {
        this.ctx.fillStyle = p.type === 'shield' ? '#00ff88' : '#ffe600';
        this.ctx.beginPath();
        this.ctx.arc(p.x, p.y, 8, 0, Math.PI * 2);
        this.ctx.fill();
      });

      // Render Particles
      this.particles.forEach(pt => {
        this.ctx.fillStyle = pt.color;
        this.ctx.fillRect(pt.x - 2, pt.y - 2, 4, 4);
      });
    }
  }

  window.addEventListener('DOMContentLoaded', () => {
    new GalaxyInvadersGame();
  });
})();
