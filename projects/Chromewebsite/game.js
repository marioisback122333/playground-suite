/**
 * CHROMA SURVIVOR: CYBER HAVOC
 * Fast-Paced Arcade Sci-Fi Roguelite Survival Engine
 * Pure Vanilla JavaScript & HTML5 Canvas
 */

(() => {
  'use strict';

  // ==========================================================================
  // 1. PROCEDURAL WEB AUDIO SYNTHESIZER
  // ==========================================================================
  class SoundManager {
    constructor() {
      this.ctx = null;
      this.sfxEnabled = true;
      this.musicEnabled = true;
      this.musicInterval = null;
      this.musicStep = 0;
      this.bpm = 124;
      this.initialized = false;
      this.musicPlaying = false;
      this.masterBgmGain = null;
    }

    init() {
      if (this.initialized) return;
      try {
        const AudioContextClass = window.AudioContext || window.webkitAudioContext;
        this.ctx = new AudioContextClass();
        this.initialized = true;
      } catch (e) {
        console.warn('AudioContext not supported or blocked:', e);
      }
    }

    ensureContext() {
      if (!this.initialized) this.init();
      if (this.ctx && this.ctx.state === 'suspended') {
        this.ctx.resume().then(() => {
          if (this.musicEnabled && !this.musicPlaying) this.startMusic();
        });
      } else if (this.ctx && this.ctx.state === 'running' && this.musicEnabled && !this.musicPlaying) {
        this.startMusic();
      }
    }

    playLaser() {
      if (!this.sfxEnabled || !this.ctx) return;
      try {
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        const now = this.ctx.currentTime;
        osc.type = 'sawtooth';
        osc.frequency.setValueAtTime(880, now);
        osc.frequency.exponentialRampToValueAtTime(110, now + 0.12);
        gain.gain.setValueAtTime(0.12, now);
        gain.gain.linearRampToValueAtTime(0.01, now + 0.12);
        osc.connect(gain);
        gain.connect(this.ctx.destination);
        osc.start(now);
        osc.stop(now + 0.12);
      } catch (e) {}
    }

    playMissile() {
      if (!this.sfxEnabled || !this.ctx) return;
      try {
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        const now = this.ctx.currentTime;
        osc.type = 'sine';
        osc.frequency.setValueAtTime(220, now);
        osc.frequency.exponentialRampToValueAtTime(600, now + 0.2);
        gain.gain.setValueAtTime(0.15, now);
        gain.gain.linearRampToValueAtTime(0.01, now + 0.2);
        osc.connect(gain);
        gain.connect(this.ctx.destination);
        osc.start(now);
        osc.stop(now + 0.2);
      } catch (e) {}
    }

    playExplosion(isLarge = false) {
      if (!this.sfxEnabled || !this.ctx) return;
      try {
        const duration = isLarge ? 0.45 : 0.25;
        const bufferSize = this.ctx.sampleRate * duration;
        const buffer = this.ctx.createBuffer(1, bufferSize, this.ctx.sampleRate);
        const data = buffer.getChannelData(0);
        for (let i = 0; i < bufferSize; i++) {
          data[i] = Math.random() * 2 - 1;
        }
        const noise = this.ctx.createBufferSource();
        noise.buffer = buffer;
        const filter = this.ctx.createBiquadFilter();
        filter.type = 'lowpass';
        filter.frequency.setValueAtTime(isLarge ? 400 : 800, this.ctx.currentTime);
        filter.frequency.linearRampToValueAtTime(40, this.ctx.currentTime + duration);

        const gain = this.ctx.createGain();
        gain.gain.setValueAtTime(isLarge ? 0.35 : 0.2, this.ctx.currentTime);
        gain.gain.linearRampToValueAtTime(0.01, this.ctx.currentTime + duration);

        noise.connect(filter);
        filter.connect(gain);
        gain.connect(this.ctx.destination);
        noise.start();
      } catch (e) {}
    }

    playHit() {
      if (!this.sfxEnabled || !this.ctx) return;
      try {
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        const now = this.ctx.currentTime;
        osc.type = 'square';
        osc.frequency.setValueAtTime(140, now);
        osc.frequency.exponentialRampToValueAtTime(60, now + 0.05);
        gain.gain.setValueAtTime(0.08, now);
        gain.gain.linearRampToValueAtTime(0.01, now + 0.05);
        osc.connect(gain);
        gain.connect(this.ctx.destination);
        osc.start(now);
        osc.stop(now + 0.05);
      } catch (e) {}
    }

    playGem() {
      if (!this.sfxEnabled || !this.ctx) return;
      try {
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        const now = this.ctx.currentTime;
        osc.type = 'sine';
        const freqs = [523.25, 659.25, 783.99, 1046.5];
        const f = freqs[Math.floor(Math.random() * freqs.length)];
        osc.frequency.setValueAtTime(f, now);
        osc.frequency.exponentialRampToValueAtTime(f * 1.5, now + 0.08);
        gain.gain.setValueAtTime(0.09, now);
        gain.gain.linearRampToValueAtTime(0.01, now + 0.08);
        osc.connect(gain);
        gain.connect(this.ctx.destination);
        osc.start(now);
        osc.stop(now + 0.08);
      } catch (e) {}
    }

    playLevelUp() {
      if (!this.sfxEnabled || !this.ctx) return;
      try {
        const notes = [440, 554.37, 659.25, 880];
        notes.forEach((freq, i) => {
          const osc = this.ctx.createOscillator();
          const gain = this.ctx.createGain();
          const now = this.ctx.currentTime + i * 0.08;
          osc.type = 'triangle';
          osc.frequency.setValueAtTime(freq, now);
          gain.gain.setValueAtTime(0.18, now);
          gain.gain.exponentialRampToValueAtTime(0.01, now + 0.25);
          osc.connect(gain);
          gain.connect(this.ctx.destination);
          osc.start(now);
          osc.stop(now + 0.25);
        });
      } catch (e) {}
    }

    playDash() {
      if (!this.sfxEnabled || !this.ctx) return;
      try {
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        const now = this.ctx.currentTime;
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(600, now);
        osc.frequency.exponentialRampToValueAtTime(150, now + 0.16);
        gain.gain.setValueAtTime(0.18, now);
        gain.gain.linearRampToValueAtTime(0.01, now + 0.16);
        osc.connect(gain);
        gain.connect(this.ctx.destination);
        osc.start(now);
        osc.stop(now + 0.16);
      } catch (e) {}
    }

    playWarning() {
      if (!this.sfxEnabled || !this.ctx) return;
      try {
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        const now = this.ctx.currentTime;
        osc.type = 'sawtooth';
        osc.frequency.setValueAtTime(280, now);
        osc.frequency.linearRampToValueAtTime(560, now + 0.18);
        gain.gain.setValueAtTime(0.2, now);
        gain.gain.linearRampToValueAtTime(0.01, now + 0.22);
        osc.connect(gain);
        gain.connect(this.ctx.destination);
        osc.start(now);
        osc.stop(now + 0.22);
      } catch (e) {}
    }

    startMusic() {
      if (this.musicInterval || !this.musicEnabled || !this.ctx || this.ctx.state !== 'running') return;

      if (!this.masterBgmGain) {
        this.masterBgmGain = this.ctx.createGain();
        this.masterBgmGain.gain.setValueAtTime(0.4, this.ctx.currentTime);
        this.masterBgmGain.connect(this.ctx.destination);
      }

      this.musicPlaying = true;
      let nextNoteTime = this.ctx.currentTime + 0.05;
      const tempo = 126;
      const secondsPer16th = (60.0 / tempo) / 4;
      let step = 0;

      // D Minor synthwave progression (Dm -> Bb -> F -> C)
      const bassProgression = [
        73.42, 73.42, 73.42, 73.42, 73.42, 73.42, 73.42, 73.42, // D2
        58.27, 58.27, 58.27, 58.27, 58.27, 58.27, 58.27, 58.27, // Bb1
        87.31, 87.31, 87.31, 87.31, 87.31, 87.31, 87.31, 87.31, // F2
        65.41, 65.41, 65.41, 65.41, 65.41, 65.41, 65.41, 65.41  // C2
      ];

      const leadProgression = [
        293.66, 349.23, 440.00, 523.25, 440.00, 349.23, 293.66, 440.00,
        233.08, 293.66, 349.23, 466.16, 349.23, 293.66, 233.08, 349.23,
        349.23, 440.00, 523.25, 698.46, 523.25, 440.00, 349.23, 523.25,
        261.63, 329.63, 392.00, 523.25, 392.00, 329.63, 261.63, 392.00
      ];

      const scheduleStep = (s, time) => {
        if (!this.musicEnabled || !this.ctx || this.ctx.state !== 'running') return;

        // 1. PUNCHY KICK on quarter notes: 0, 4, 8, 12, 16, 20, 24, 28
        if (s % 4 === 0) {
          try {
            const osc = this.ctx.createOscillator();
            const gain = this.ctx.createGain();
            osc.type = 'sine';
            osc.frequency.setValueAtTime(240, time);
            osc.frequency.exponentialRampToValueAtTime(45, time + 0.12);
            gain.gain.setValueAtTime(0.48, time);
            gain.gain.exponentialRampToValueAtTime(0.001, time + 0.18);
            osc.connect(gain);
            gain.connect(this.masterBgmGain);
            osc.start(time);
            osc.stop(time + 0.18);
          } catch (e) {}
        }

        // 2. CRISP CYBER SNARE on beats 2 and 4 (steps 4, 12, 20, 28)
        if (s % 8 === 4) {
          try {
            const bufSize = Math.floor(this.ctx.sampleRate * 0.12);
            const buf = this.ctx.createBuffer(1, bufSize, this.ctx.sampleRate);
            const data = buf.getChannelData(0);
            for (let i = 0; i < bufSize; i++) data[i] = Math.random() * 2 - 1;
            const noise = this.ctx.createBufferSource();
            noise.buffer = buf;
            const filter = this.ctx.createBiquadFilter();
            filter.type = 'bandpass';
            filter.frequency.setValueAtTime(1600, time);
            const gain = this.ctx.createGain();
            gain.gain.setValueAtTime(0.24, time);
            gain.gain.exponentialRampToValueAtTime(0.001, time + 0.12);
            noise.connect(filter);
            filter.connect(gain);
            gain.connect(this.masterBgmGain);
            noise.start(time);
          } catch (e) {}
        }

        // 3. HI-HAT on offbeats
        if (s % 2 === 0) {
          try {
            const bufSize = Math.floor(this.ctx.sampleRate * 0.04);
            const buf = this.ctx.createBuffer(1, bufSize, this.ctx.sampleRate);
            const data = buf.getChannelData(0);
            for (let i = 0; i < bufSize; i++) data[i] = Math.random() * 2 - 1;
            const noise = this.ctx.createBufferSource();
            noise.buffer = buf;
            const filter = this.ctx.createBiquadFilter();
            filter.type = 'highpass';
            filter.frequency.setValueAtTime(7000, time);
            const gain = this.ctx.createGain();
            gain.gain.setValueAtTime(s % 4 === 2 ? 0.08 : 0.04, time);
            gain.gain.exponentialRampToValueAtTime(0.001, time + 0.04);
            noise.connect(filter);
            filter.connect(gain);
            gain.connect(this.masterBgmGain);
            noise.start(time);
          } catch (e) {}
        }

        // 4. ROLLING SYNTH BASSLINE (every 16th note, punchy saw with lowpass)
        try {
          const bFreq = bassProgression[s % bassProgression.length];
          const oct = (s % 4 === 2 || s % 4 === 3) ? 2 : 1;
          const osc = this.ctx.createOscillator();
          const filter = this.ctx.createBiquadFilter();
          const gain = this.ctx.createGain();
          osc.type = 'sawtooth';
          osc.frequency.setValueAtTime(bFreq * oct, time);
          filter.type = 'lowpass';
          filter.frequency.setValueAtTime(650, time);
          filter.frequency.exponentialRampToValueAtTime(200, time + 0.1);
          gain.gain.setValueAtTime(0.22, time);
          gain.gain.exponentialRampToValueAtTime(0.01, time + 0.11);
          osc.connect(filter);
          filter.connect(gain);
          gain.connect(this.masterBgmGain);
          osc.start(time);
          osc.stop(time + 0.11);
        } catch (e) {}

        // 5. CATCHY SYNTH LEAD ARPEGGIO
        if (s % 2 === 0) {
          try {
            const lFreq = leadProgression[s % leadProgression.length];
            const osc = this.ctx.createOscillator();
            const filter = this.ctx.createBiquadFilter();
            const gain = this.ctx.createGain();
            osc.type = 'square';
            osc.frequency.setValueAtTime(lFreq, time);
            filter.type = 'lowpass';
            filter.frequency.setValueAtTime(2200, time);
            filter.frequency.exponentialRampToValueAtTime(800, time + 0.12);
            gain.gain.setValueAtTime(0.12, time);
            gain.gain.exponentialRampToValueAtTime(0.005, time + 0.13);
            osc.connect(filter);
            filter.connect(gain);
            gain.connect(this.masterBgmGain);
            osc.start(time);
            osc.stop(time + 0.13);
          } catch (e) {}
        }
      };

      const scheduler = () => {
        if (!this.musicPlaying || !this.ctx) return;
        const lookahead = 0.12;
        while (nextNoteTime < this.ctx.currentTime + lookahead) {
          scheduleStep(step, nextNoteTime);
          nextNoteTime += secondsPer16th;
          step = (step + 1) % 32;
        }
        this.musicInterval = setTimeout(scheduler, 35);
      };

      scheduler();
    }

    stopMusic() {
      this.musicPlaying = false;
      if (this.musicInterval) {
        clearTimeout(this.musicInterval);
        this.musicInterval = null;
      }
    }
  }

  const audio = new SoundManager();

  // ==========================================================================
  // 2. CONFIGURATION & SHIPS DATA
  // ==========================================================================
  const SHIPS = {
    striker: {
      id: 'striker',
      name: 'APEX STRIKER',
      role: 'Balanced Fighter',
      desc: 'Versatile chassis with dual autocannons and solid defense.',
      color: '#00f3ff',
      maxHp: 100,
      speed: 4.8,
      shield: 20,
      dashCooldown: 2.2,
      primaryWeapon: 'blaster',
      drawIcon(ctx, x, y, size) {
        ctx.save();
        ctx.translate(x, y);
        ctx.strokeStyle = '#00f3ff';
        ctx.fillStyle = 'rgba(0, 243, 255, 0.25)';
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.moveTo(0, -size);
        ctx.lineTo(size * 0.8, size * 0.8);
        ctx.lineTo(0, size * 0.4);
        ctx.lineTo(-size * 0.8, size * 0.8);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.restore();
      }
    },
    valkyrie: {
      id: 'valkyrie',
      name: 'VALKYRIE INTERCEPTOR',
      role: 'Agile & Homing',
      desc: 'High velocity vessel equipped with homing micro-missiles.',
      color: '#ff007f',
      maxHp: 80,
      speed: 5.8,
      shield: 10,
      dashCooldown: 1.5,
      primaryWeapon: 'missiles',
      drawIcon(ctx, x, y, size) {
        ctx.save();
        ctx.translate(x, y);
        ctx.strokeStyle = '#ff007f';
        ctx.fillStyle = 'rgba(255, 0, 127, 0.25)';
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.moveTo(0, -size);
        ctx.lineTo(size, size);
        ctx.lineTo(size * 0.3, size * 0.4);
        ctx.lineTo(0, size * 0.6);
        ctx.lineTo(-size * 0.3, size * 0.4);
        ctx.lineTo(-size, size);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.restore();
      }
    },
    titan: {
      id: 'titan',
      name: 'TITAN DREADNOUGHT',
      role: 'Heavy Tank',
      desc: 'Reinforced hull and heavy barrier shields. Orbiting Void Blades.',
      color: '#ffe600',
      maxHp: 160,
      speed: 3.8,
      shield: 60,
      dashCooldown: 3.0,
      primaryWeapon: 'blades',
      drawIcon(ctx, x, y, size) {
        ctx.save();
        ctx.translate(x, y);
        ctx.strokeStyle = '#ffe600';
        ctx.fillStyle = 'rgba(255, 230, 0, 0.25)';
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.moveTo(0, -size);
        ctx.lineTo(size * 0.9, -size * 0.2);
        ctx.lineTo(size * 0.7, size * 0.9);
        ctx.lineTo(-size * 0.7, size * 0.9);
        ctx.lineTo(-size * 0.9, -size * 0.2);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.restore();
      }
    },
    phantom: {
      id: 'phantom',
      name: 'TESLA PHANTOM',
      role: 'Tech & AoE',
      desc: 'Discharges chain lightning that arcs across entire enemy swarms.',
      color: '#00ff88',
      maxHp: 90,
      speed: 5.0,
      shield: 30,
      dashCooldown: 2.0,
      primaryWeapon: 'lightning',
      drawIcon(ctx, x, y, size) {
        ctx.save();
        ctx.translate(x, y);
        ctx.strokeStyle = '#00ff88';
        ctx.fillStyle = 'rgba(0, 255, 136, 0.25)';
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.moveTo(0, -size);
        ctx.lineTo(size * 0.6, 0);
        ctx.lineTo(size * 0.3, size * 0.8);
        ctx.lineTo(0, size * 0.3);
        ctx.lineTo(-size * 0.3, size * 0.8);
        ctx.lineTo(-size * 0.6, 0);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
        ctx.restore();
      }
    }
  };

  // Upgrades Pool
  const UPGRADE_POOL = [
    {
      id: 'blaster_upgrade',
      title: 'Plasma Blaster',
      icon: '💥',
      rarity: 'common',
      type: 'weapon',
      maxLevel: 5,
      desc: (lvl) => lvl === 0 ? 'Equip dual forward plasma cannons.' : `Upgrade fire rate (+25%) & multi-shot barrels (Lv ${lvl+1}).`
    },
    {
      id: 'missiles',
      title: 'Homing Micro-Missiles',
      icon: '🚀',
      rarity: 'rare',
      type: 'weapon',
      maxLevel: 5,
      desc: (lvl) => lvl === 0 ? 'Launch self-guiding missiles at nearby enemies.' : `Increase missile salvo count & blast radius (Lv ${lvl+1}).`
    },
    {
      id: 'blades',
      title: 'Orbital Void Blades',
      icon: '🌀',
      rarity: 'rare',
      type: 'weapon',
      maxLevel: 5,
      desc: (lvl) => lvl === 0 ? 'Summon rotating energy blades that shred contact foes.' : `Add +1 blade and increase rotation velocity (Lv ${lvl+1}).`
    },
    {
      id: 'lightning',
      title: 'Chain Lightning Coil',
      icon: '⚡',
      rarity: 'epic',
      type: 'weapon',
      maxLevel: 5,
      desc: (lvl) => lvl === 0 ? 'Discharge periodic electric arcs jumping between enemies.' : `Increase jump targets and shock damage (Lv ${lvl+1}).`
    },
    {
      id: 'drone',
      title: 'Support Combat Drone',
      icon: '🛸',
      rarity: 'epic',
      type: 'weapon',
      maxLevel: 5,
      desc: (lvl) => lvl === 0 ? 'Deploy an autonomous companion drone providing fire support.' : `Upgrade drone blaster fire rate & damage (Lv ${lvl+1}).`
    },
    {
      id: 'cryo',
      title: 'Cryo EMP Blast',
      icon: '❄️',
      rarity: 'rare',
      type: 'weapon',
      maxLevel: 5,
      desc: (lvl) => lvl === 0 ? 'Periodically release a freeze shockwave slowing all foes by 50%.' : `Increase freeze radius & reduce recharge cooldown (Lv ${lvl+1}).`
    },
    {
      id: 'overclock',
      title: 'Overclock Core',
      icon: '⚙️',
      rarity: 'common',
      type: 'passive',
      maxLevel: 5,
      desc: (lvl) => `+15% Global Attack Speed & Projectile Speed (Lv ${lvl+1}).`
    },
    {
      id: 'hull',
      title: 'Nanite Hull Plating',
      icon: '🛡️',
      rarity: 'common',
      type: 'passive',
      maxLevel: 5,
      desc: (lvl) => `+25 Max HP and +0.5 HP/sec auto-repair (Lv ${lvl+1}).`
    },
    {
      id: 'magnet',
      title: 'Graviton Vacuum',
      icon: '🧲',
      rarity: 'common',
      type: 'passive',
      maxLevel: 5,
      desc: (lvl) => `+40% XP & Item Attraction Radius (Lv ${lvl+1}).`
    },
    {
      id: 'thruster',
      title: 'Hyper Thrusters',
      icon: '👟',
      rarity: 'common',
      type: 'passive',
      maxLevel: 5,
      desc: (lvl) => `+12% Movement Speed & -15% Dash Cooldown (Lv ${lvl+1}).`
    },
    {
      id: 'crit',
      title: 'Critical Matrix',
      icon: '🎯',
      rarity: 'rare',
      type: 'passive',
      maxLevel: 5,
      desc: (lvl) => `+12% Critical Hit Chance and +30% Crit Damage (Lv ${lvl+1}).`
    },
    {
      id: 'barrier',
      title: 'Plasma Shield Generator',
      icon: '🌐',
      rarity: 'rare',
      type: 'passive',
      maxLevel: 5,
      desc: (lvl) => `+35 Max Energy Barrier and faster recharge (Lv ${lvl+1}).`
    }
  ];

  // ==========================================================================
  // 3. STORAGE & STATS TRACKER
  // ==========================================================================
  const Storage = {
    get(key, def) {
      try {
        const val = localStorage.getItem('chroma_' + key);
        return val ? JSON.parse(val) : def;
      } catch (e) {
        return def;
      }
    },
    set(key, val) {
      try {
        localStorage.setItem('chroma_' + key, JSON.stringify(val));
      } catch (e) {}
    }
  };

  // ==========================================================================
  // 4. MAIN GAME STATE
  // ==========================================================================
  class Game {
    constructor() {
      this.canvas = document.getElementById('gameCanvas');
      this.ctx = this.canvas.getContext('2d');

      // State
      this.state = 'MENU'; // 'MENU', 'PLAYING', 'LEVELUP', 'PAUSED', 'GAMEOVER'
      this.selectedShipKey = 'striker';
      this.autoAim = true;

      // Telemetry
      this.score = 0;
      this.kills = 0;
      this.bossesKilled = 0;
      this.totalDamageDealt = 0;
      this.timeSurvived = 0; // seconds
      this.level = 1;
      this.xp = 0;
      this.xpNeeded = 100;

      // Entities
      this.player = null;
      this.enemies = [];
      this.bullets = [];
      this.enemyBullets = [];
      this.particles = [];
      this.floatingTexts = [];
      this.pickups = [];
      this.boss = null;

      // Spawning
      this.enemySpawnTimer = 0;
      this.enemySpawnInterval = 1.0;
      this.bossSpawnTimer = 60; // First boss at 60s
      this.nextBossDue = 60;

      // Screen Shake
      this.shakeDuration = 0;
      this.shakeIntensity = 0;

      // Upgrades applied: map upgrade_id -> current level
      this.activeUpgrades = {};

      // Input
      this.keys = {};
      this.mouse = { x: 0, y: 0, worldX: 0, worldY: 0, isDown: false };
      this.touch = { active: false, startX: 0, startY: 0, currX: 0, currY: 0, dirX: 0, dirY: 0 };

      // Background Stars & Grid
      this.stars = [];
      this.worldSize = { width: 3600, height: 3600 };

      // High Scores
      this.highScore = Storage.get('high_score', 0);
      this.bestTime = Storage.get('best_time', 0);

      this.initEvents();
      this.resizeCanvas();
      this.initStars();
      this.initUI();
      this.updateMenuRecords();

      this.lastTime = performance.now();
      requestAnimationFrame(this.gameLoop.bind(this));
    }

    initStars() {
      this.stars = [];
      for (let i = 0; i < 300; i++) {
        this.stars.push({
          x: Math.random() * this.worldSize.width - this.worldSize.width / 2,
          y: Math.random() * this.worldSize.height - this.worldSize.height / 2,
          size: Math.random() * 2 + 0.5,
          color: ['#00f3ff', '#ff007f', '#ffffff', '#ffe600'][Math.floor(Math.random() * 4)],
          speed: Math.random() * 0.3 + 0.1
        });
      }
    }

    resizeCanvas() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      this.width = window.innerWidth;
      this.height = window.innerHeight;
      this.canvas.width = Math.floor(this.width * dpr);
      this.canvas.height = Math.floor(this.height * dpr);
      this.canvas.style.width = this.width + 'px';
      this.canvas.style.height = this.height + 'px';
      this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    initEvents() {
      window.addEventListener('resize', () => this.resizeCanvas());

      // Keyboard
      window.addEventListener('keydown', (e) => {
        this.keys[e.key.toLowerCase()] = true;
        this.keys[e.code] = true;

        if (this.state === 'PLAYING') {
          if (e.key === 'p' || e.key === 'P' || e.key === 'Escape') {
            this.togglePause();
          } else if (e.code === 'Space' || e.code === 'ShiftLeft' || e.code === 'ShiftRight') {
            if (this.player) this.player.triggerDash();
          }
        } else if (this.state === 'LEVELUP') {
          if (['1', '2', '3'].includes(e.key)) {
            const idx = parseInt(e.key, 10) - 1;
            const card = document.querySelectorAll('.upgrade-card')[idx];
            if (card) card.click();
          }
        } else if (this.state === 'MENU' && (e.code === 'Space' || e.key === 'Enter')) {
          this.startNewGame();
        } else if (this.state === 'GAMEOVER' && (e.code === 'Space' || e.key === 'Enter')) {
          this.startNewGame();
        }
      });

      window.addEventListener('keyup', (e) => {
        this.keys[e.key.toLowerCase()] = false;
        this.keys[e.code] = false;
      });

      // Mouse
      window.addEventListener('mousemove', (e) => {
        this.mouse.x = e.clientX;
        this.mouse.y = e.clientY;
        if (this.player) {
          this.mouse.worldX = this.player.x + (e.clientX - this.width / 2);
          this.mouse.worldY = this.player.y + (e.clientY - this.height / 2);
        }
      });

      window.addEventListener('mousedown', () => {
        audio.ensureContext();
        this.mouse.isDown = true;
      });

      window.addEventListener('mouseup', () => {
        this.mouse.isDown = false;
      });

      // Touch Virtual Joystick
      const joystickZone = document.getElementById('touch-joystick-zone');
      const joystickKnob = document.getElementById('touch-joystick-knob');
      const touchDashBtn = document.getElementById('touch-dash-btn');

      const handleTouchStart = (e) => {
        audio.ensureContext();
        const t = e.targetTouches[0];
        const rect = joystickZone.getBoundingClientRect();
        this.touch.startX = rect.left + rect.width / 2;
        this.touch.startY = rect.top + rect.height / 2;
        this.touch.active = true;
        this.touchMove(t.clientX, t.clientY, joystickKnob);
      };

      const handleTouchMove = (e) => {
        if (!this.touch.active) return;
        const t = e.targetTouches[0];
        this.touchMove(t.clientX, t.clientY, joystickKnob);
      };

      const handleTouchEnd = () => {
        this.touch.active = false;
        this.touch.dirX = 0;
        this.touch.dirY = 0;
        joystickKnob.style.transform = `translate(-50%, -50%)`;
      };

      if (joystickZone) {
        joystickZone.addEventListener('touchstart', handleTouchStart, { passive: false });
        joystickZone.addEventListener('touchmove', handleTouchMove, { passive: false });
        joystickZone.addEventListener('touchend', handleTouchEnd);
        joystickZone.addEventListener('touchcancel', handleTouchEnd);
      }

      if (touchDashBtn) {
        touchDashBtn.addEventListener('touchstart', (e) => {
          e.preventDefault();
          audio.ensureContext();
          if (this.player) this.player.triggerDash();
        });
      }

      // Check for touch device to show mobile controls
      if ('ontouchstart' in window || navigator.maxTouchPoints > 0) {
        const touchContainer = document.getElementById('touch-controls');
        if (touchContainer) touchContainer.classList.remove('hidden');
      }
    }

    touchMove(cx, cy, knob) {
      const dx = cx - this.touch.startX;
      const dy = cy - this.touch.startY;
      const dist = Math.hypot(dx, dy);
      const maxRadius = 45;
      const angle = Math.atan2(dy, dx);
      const clampedDist = Math.min(dist, maxRadius);
      const kx = Math.cos(angle) * clampedDist;
      const ky = Math.sin(angle) * clampedDist;

      knob.style.transform = `translate(calc(-50% + ${kx}px), calc(-50% + ${ky}px))`;
      this.touch.dirX = kx / maxRadius;
      this.touch.dirY = ky / maxRadius;
    }

    initUI() {
      // Ship selector in Main Menu
      const shipListContainer = document.getElementById('ship-selection-list');
      shipListContainer.innerHTML = '';
      Object.keys(SHIPS).forEach((key) => {
        const s = SHIPS[key];
        const card = document.createElement('div');
        card.className = `ship-card ${key === this.selectedShipKey ? 'selected' : ''}`;
        card.id = `ship-card-${key}`;

        const canvas = document.createElement('canvas');
        canvas.className = 'ship-preview-canvas';
        canvas.width = 60;
        canvas.height = 60;
        const cctx = canvas.getContext('2d');
        s.drawIcon(cctx, 30, 30, 20);

        card.innerHTML = `
          <div class="ship-name">${s.name}</div>
          <div class="ship-role">${s.role}</div>
          <div class="ship-desc">${s.desc}</div>
        `;
        card.prepend(canvas);

        card.addEventListener('click', () => {
          document.querySelectorAll('.ship-card').forEach(c => c.classList.remove('selected'));
          card.classList.add('selected');
          this.selectedShipKey = key;
          audio.ensureContext();
          audio.playGem();
        });

        shipListContainer.appendChild(card);
      });

      // Buttons
      document.getElementById('btn-start-game').addEventListener('click', () => {
        audio.ensureContext();
        this.startNewGame();
      });

      document.getElementById('btn-pause-toggle').addEventListener('click', () => {
        this.togglePause();
      });

      document.getElementById('btn-resume-game').addEventListener('click', () => {
        this.togglePause();
      });

      document.getElementById('btn-restart-game').addEventListener('click', () => {
        this.startNewGame();
      });

      document.getElementById('btn-play-again').addEventListener('click', () => {
        this.startNewGame();
      });

      document.getElementById('btn-return-menu').addEventListener('click', () => {
        this.openMenu();
      });

      // Audio checkboxes
      const chkAudio = document.getElementById('chk-audio');
      const chkMusic = document.getElementById('chk-music');
      const chkPauseSfx = document.getElementById('chk-pause-sfx');
      const chkPauseMusic = document.getElementById('chk-pause-music');
      const chkAutoAim = document.getElementById('chk-autoaim');

      const syncAudio = (sfx, music) => {
        audio.sfxEnabled = sfx;
        audio.musicEnabled = music;
        chkAudio.checked = sfx;
        chkPauseSfx.checked = sfx;
        chkMusic.checked = music;
        chkPauseMusic.checked = music;
        if (music) {
          audio.ensureContext();
        } else {
          audio.stopMusic();
        }
      };

      chkAudio.addEventListener('change', (e) => syncAudio(e.target.checked, audio.musicEnabled));
      chkPauseSfx.addEventListener('change', (e) => syncAudio(e.target.checked, audio.musicEnabled));
      chkMusic.addEventListener('change', (e) => syncAudio(audio.sfxEnabled, e.target.checked));
      chkPauseMusic.addEventListener('change', (e) => syncAudio(audio.sfxEnabled, e.target.checked));

      chkAutoAim.checked = this.autoAim;
      chkAutoAim.addEventListener('change', (e) => {
        this.autoAim = e.target.checked;
      });
    }

    updateMenuRecords() {
      const min = Math.floor(this.bestTime / 60).toString().padStart(2, '0');
      const sec = Math.floor(this.bestTime % 60).toString().padStart(2, '0');
      document.getElementById('menu-high-score').innerText = this.highScore.toLocaleString();
      document.getElementById('menu-best-time').innerText = `${min}:${sec}`;
    }

    startNewGame() {
      audio.ensureContext();
      this.state = 'PLAYING';

      // Reset Telemetry
      this.score = 0;
      this.kills = 0;
      this.bossesKilled = 0;
      this.totalDamageDealt = 0;
      this.timeSurvived = 0;
      this.level = 1;
      this.xp = 0;
      this.xpNeeded = 100;
      this.enemySpawnTimer = 0;
      this.enemySpawnInterval = 0.9;
      this.nextBossDue = 60;
      this.shakeDuration = 0;
      this.shakeIntensity = 0;

      // Reset Entities
      this.enemies = [];
      this.bullets = [];
      this.enemyBullets = [];
      this.particles = [];
      this.floatingTexts = [];
      this.pickups = [];
      this.boss = null;
      this.activeUpgrades = {};

      // Create Player
      const shipConfig = SHIPS[this.selectedShipKey] || SHIPS.striker;
      this.player = new Player(this, shipConfig);

      // Give initial ship weapon
      this.applyUpgrade(shipConfig.primaryWeapon, true);

      // UI Views
      document.getElementById('screen-main-menu').classList.add('hidden');
      document.getElementById('screen-levelup').classList.add('hidden');
      document.getElementById('screen-pause').classList.add('hidden');
      document.getElementById('screen-gameover').classList.add('hidden');
      document.getElementById('boss-warning').classList.add('hidden');
      document.getElementById('hud').classList.remove('hidden');

      this.updateHUD();
      this.showToast(`MISSION COMMENCED: ${shipConfig.name}`);
    }

    openMenu() {
      this.state = 'MENU';
      document.getElementById('hud').classList.add('hidden');
      document.getElementById('screen-levelup').classList.add('hidden');
      document.getElementById('screen-pause').classList.add('hidden');
      document.getElementById('screen-gameover').classList.add('hidden');
      document.getElementById('screen-main-menu').classList.remove('hidden');
      this.updateMenuRecords();
    }

    togglePause() {
      if (this.state === 'PLAYING') {
        this.state = 'PAUSED';
        const min = Math.floor(this.timeSurvived / 60).toString().padStart(2, '0');
        const sec = Math.floor(this.timeSurvived % 60).toString().padStart(2, '0');
        document.getElementById('pause-timer').innerText = `${min}:${sec}`;
        document.getElementById('pause-kills').innerText = this.kills;
        document.getElementById('pause-score').innerText = this.score.toLocaleString();

        // Render loadout preview in pause
        const pauseList = document.getElementById('pause-loadout-list');
        pauseList.innerHTML = '';
        Object.keys(this.activeUpgrades).forEach((id) => {
          const item = UPGRADE_POOL.find(u => u.id === id);
          if (item) {
            const tile = document.createElement('div');
            tile.className = 'loadout-tile';
            tile.innerHTML = `<span>${item.icon}</span> <strong>${item.title}</strong> Lv.${this.activeUpgrades[id]}`;
            pauseList.appendChild(tile);
          }
        });

        document.getElementById('screen-pause').classList.remove('hidden');
      } else if (this.state === 'PAUSED') {
        this.state = 'PLAYING';
        document.getElementById('screen-pause').classList.add('hidden');
      }
    }

    triggerScreenShake(intensity = 6, duration = 0.25) {
      this.shakeIntensity = intensity;
      this.shakeDuration = duration;
    }

    showToast(message) {
      const banner = document.getElementById('game-toast');
      banner.innerText = message;
      banner.classList.remove('hidden');
      clearTimeout(this._toastTimeout);
      this._toastTimeout = setTimeout(() => {
        banner.classList.add('hidden');
      }, 2500);
    }

    addScore(pts) {
      this.score += pts;
      document.getElementById('hud-score').innerText = this.score.toLocaleString();
    }

    addXP(amount) {
      this.xp += amount;
      while (this.xp >= this.xpNeeded) {
        this.xp -= this.xpNeeded;
        this.level++;
        this.xpNeeded = Math.floor(this.xpNeeded * 1.35 + 40);
        this.triggerLevelUp();
      }
      this.updateHUD();
    }

    triggerLevelUp() {
      audio.playLevelUp();
      this.state = 'LEVELUP';

      // Pick 3 random upgrades from pool
      const available = UPGRADE_POOL.filter(u => {
        const curLvl = this.activeUpgrades[u.id] || 0;
        return curLvl < u.maxLevel;
      });

      // Shuffle
      const choices = available.sort(() => 0.5 - Math.random()).slice(0, 3);

      const container = document.getElementById('upgrade-choices-container');
      container.innerHTML = '';

      choices.forEach((up, index) => {
        const curLvl = this.activeUpgrades[up.id] || 0;
        const card = document.createElement('div');
        card.className = `upgrade-card ${up.rarity}`;
        card.innerHTML = `
          <div class="upgrade-card-key">${index + 1}</div>
          <div class="upgrade-card-icon">${up.icon}</div>
          <div class="upgrade-card-title">${up.title}</div>
          <div class="upgrade-card-level">Tier ${curLvl + 1} / ${up.maxLevel}</div>
          <div class="upgrade-card-desc">${up.desc(curLvl)}</div>
        `;
        card.addEventListener('click', () => {
          this.applyUpgrade(up.id);
          document.getElementById('screen-levelup').classList.add('hidden');
          this.state = 'PLAYING';
        });
        container.appendChild(card);
      });

      // In case all maxed out (rare)
      if (choices.length === 0) {
        const healCard = document.createElement('div');
        healCard.className = 'upgrade-card epic';
        healCard.innerHTML = `
          <div class="upgrade-card-key">1</div>
          <div class="upgrade-card-icon">💖</div>
          <div class="upgrade-card-title">Nanite Full Restore</div>
          <div class="upgrade-card-level">MAX OVERDRIVE</div>
          <div class="upgrade-card-desc">Instantly restore 100% Hull & Barrier shield integrity.</div>
        `;
        healCard.addEventListener('click', () => {
          this.player.hp = this.player.maxHp;
          this.player.shield = this.player.maxShield;
          document.getElementById('screen-levelup').classList.add('hidden');
          this.state = 'PLAYING';
        });
        container.appendChild(healCard);
      }

      document.getElementById('screen-levelup').classList.remove('hidden');
    }

    applyUpgrade(upgradeId, silent = false) {
      this.activeUpgrades[upgradeId] = (this.activeUpgrades[upgradeId] || 0) + 1;
      const lvl = this.activeUpgrades[upgradeId];

      if (!silent) {
        const info = UPGRADE_POOL.find(u => u.id === upgradeId);
        if (info) this.showToast(`UPGRADE: ${info.title} Tier ${lvl}`);
      }

      // Apply passive modifiers immediately
      if (upgradeId === 'hull') {
        this.player.maxHp += 25;
        this.player.hp = Math.min(this.player.hp + 25, this.player.maxHp);
        this.player.hpRegen += 0.5;
      } else if (upgradeId === 'barrier') {
        this.player.maxShield += 35;
        this.player.shield = this.player.maxShield;
      } else if (upgradeId === 'thruster') {
        this.player.speedMultiplier += 0.12;
        this.player.dashCooldownMax *= 0.85;
      } else if (upgradeId === 'overclock') {
        this.player.attackSpeedMultiplier += 0.15;
      } else if (upgradeId === 'magnet') {
        this.player.magnetRadius += 55;
      } else if (upgradeId === 'crit') {
        this.player.critChance += 0.12;
        this.player.critMultiplier += 0.3;
      }

      this.updateLoadoutRibbon();
      this.updateHUD();
    }

    updateLoadoutRibbon() {
      const ribbon = document.getElementById('hud-loadout');
      ribbon.innerHTML = '';
      Object.keys(this.activeUpgrades).forEach((id) => {
        const item = UPGRADE_POOL.find(u => u.id === id);
        if (item) {
          const badge = document.createElement('div');
          badge.className = 'loadout-icon-badge';
          badge.title = `${item.title} (Tier ${this.activeUpgrades[id]})`;
          badge.innerHTML = `${item.icon} <span class="badge-tier">${this.activeUpgrades[id]}</span>`;
          ribbon.appendChild(badge);
        }
      });
    }

    updateHUD() {
      if (!this.player) return;
      // XP
      const xpPercent = Math.min(100, Math.floor((this.xp / this.xpNeeded) * 100));
      document.getElementById('hud-xp-fill').style.width = xpPercent + '%';
      document.getElementById('hud-xp-curr').innerText = this.xp;
      document.getElementById('hud-xp-next').innerText = this.xpNeeded;
      document.getElementById('hud-level').innerText = this.level;

      // HP & Shield
      const hpPercent = Math.max(0, Math.min(100, (this.player.hp / this.player.maxHp) * 100));
      document.getElementById('hud-hp-fill').style.width = hpPercent + '%';
      document.getElementById('hud-hp-text').innerText = `${Math.ceil(this.player.hp)}/${this.player.maxHp}`;

      const shieldPercent = this.player.maxShield > 0
        ? Math.max(0, Math.min(100, (this.player.shield / this.player.maxShield) * 100))
        : 0;
      document.getElementById('hud-shield-fill').style.width = shieldPercent + '%';
      document.getElementById('hud-shield-text').innerText = Math.ceil(this.player.shield);

      // Timer & Kills
      const min = Math.floor(this.timeSurvived / 60).toString().padStart(2, '0');
      const sec = Math.floor(this.timeSurvived % 60).toString().padStart(2, '0');
      document.getElementById('hud-timer').innerText = `${min}:${sec}`;
      document.getElementById('hud-kills').innerText = this.kills;

      // Boss Bar if Boss active
      const bossBar = document.getElementById('boss-warning');
      if (this.boss && this.boss.alive) {
        bossBar.classList.remove('hidden');
        document.getElementById('boss-name').innerText = this.boss.name;
        const bPercent = Math.max(0, Math.min(100, (this.boss.hp / this.boss.maxHp) * 100));
        document.getElementById('boss-hp-fill').style.width = bPercent + '%';
      } else {
        bossBar.classList.add('hidden');
      }

      // Dash Cooldown Mobile overlay
      const dashOverlay = document.getElementById('touch-dash-cooldown');
      if (dashOverlay) {
        const cdPercent = (this.player.dashTimer / this.player.dashCooldownMax) * 100;
        dashOverlay.style.height = cdPercent + '%';
      }
    }

    triggerGameOver() {
      audio.playExplosion(true);
      this.state = 'GAMEOVER';

      // Check high records
      let isNewRecord = false;
      if (this.score > this.highScore) {
        this.highScore = this.score;
        Storage.set('high_score', this.highScore);
        isNewRecord = true;
      }
      if (this.timeSurvived > this.bestTime) {
        this.bestTime = this.timeSurvived;
        Storage.set('best_time', this.bestTime);
      }

      const recordBadge = document.getElementById('new-record-alert');
      if (isNewRecord) {
        recordBadge.classList.remove('hidden');
      } else {
        recordBadge.classList.add('hidden');
      }

      const min = Math.floor(this.timeSurvived / 60).toString().padStart(2, '0');
      const sec = Math.floor(this.timeSurvived % 60).toString().padStart(2, '0');

      document.getElementById('go-score').innerText = this.score.toLocaleString();
      document.getElementById('go-time').innerText = `${min}:${sec}`;
      document.getElementById('go-level').innerText = this.level;
      document.getElementById('go-kills').innerText = this.kills;
      document.getElementById('go-bosses').innerText = this.bossesKilled;
      document.getElementById('go-damage').innerText = Math.floor(this.totalDamageDealt).toLocaleString();

      document.getElementById('screen-gameover').classList.remove('hidden');
    }

    // ========================================================================
    // 5. UPDATE AND RENDER LOOP
    // ========================================================================
    gameLoop(now) {
      const dt = Math.min((now - this.lastTime) / 1000, 0.1);
      this.lastTime = now;

      if (this.state === 'PLAYING') {
        this.update(dt);
      }

      this.render();
      requestAnimationFrame(this.gameLoop.bind(this));
    }

    update(dt) {
      this.timeSurvived += dt;

      // Spawning Progression
      this.enemySpawnTimer += dt;
      this.enemySpawnInterval = Math.max(0.25, 1.0 - (this.timeSurvived / 300) * 0.75);

      if (this.enemySpawnTimer >= this.enemySpawnInterval) {
        this.enemySpawnTimer = 0;
        this.spawnEnemyWave();
      }

      // Boss Spawning
      if (this.timeSurvived >= this.nextBossDue && (!this.boss || !this.boss.alive)) {
        this.spawnBoss();
        this.nextBossDue += 60; // Next boss 60 seconds later
      }

      // Update Screen Shake
      if (this.shakeDuration > 0) {
        this.shakeDuration -= dt;
      }

      // Update Player
      this.player.update(dt);

      // Update Boss
      if (this.boss) {
        this.boss.update(dt);
        if (!this.boss.alive) {
          this.boss = null;
        }
      }

      // Update Enemies
      for (let i = this.enemies.length - 1; i >= 0; i--) {
        const e = this.enemies[i];
        e.update(dt);
        if (!e.alive) {
          this.enemies.splice(i, 1);
        }
      }

      // Update Bullets
      for (let i = this.bullets.length - 1; i >= 0; i--) {
        const b = this.bullets[i];
        b.update(dt);
        if (!b.alive) {
          this.bullets.splice(i, 1);
        }
      }

      // Update Enemy Bullets
      for (let i = this.enemyBullets.length - 1; i >= 0; i--) {
        const eb = this.enemyBullets[i];
        eb.update(dt);
        if (!eb.alive) {
          this.enemyBullets.splice(i, 1);
        }
      }

      // Update Pickups
      for (let i = this.pickups.length - 1; i >= 0; i--) {
        const p = this.pickups[i];
        p.update(dt, this.player);
        if (!p.alive) {
          this.pickups.splice(i, 1);
        }
      }

      // Update Particles
      for (let i = this.particles.length - 1; i >= 0; i--) {
        const pt = this.particles[i];
        pt.update(dt);
        if (!pt.alive) {
          this.particles.splice(i, 1);
        }
      }

      // Update Floating Numbers
      for (let i = this.floatingTexts.length - 1; i >= 0; i--) {
        const ft = this.floatingTexts[i];
        ft.update(dt);
        if (!ft.alive) {
          this.floatingTexts.splice(i, 1);
        }
      }

      this.updateHUD();
    }

    spawnEnemyWave() {
      // Pick random spawn point on perimeter outside camera viewport
      const angle = Math.random() * Math.PI * 2;
      const dist = Math.hypot(this.width, this.height) * 0.65;
      const x = this.player.x + Math.cos(angle) * dist;
      const y = this.player.y + Math.sin(angle) * dist;

      // Determine Enemy Type based on game progression
      const r = Math.random();
      let type = 'scout';

      if (this.timeSurvived > 80 && r < 0.2) {
        type = 'spectre';
      } else if (this.timeSurvived > 50 && r < 0.35) {
        type = 'brute';
      } else if (this.timeSurvived > 30 && r < 0.55) {
        type = 'spitter';
      } else if (this.timeSurvived > 15 && r < 0.75) {
        type = 'stalker';
      }

      // Elite variant chance
      const isElite = Math.random() < Math.min(0.2, 0.04 + this.timeSurvived * 0.0005);
      this.enemies.push(new Enemy(this, x, y, type, isElite));
    }

    spawnBoss() {
      audio.playWarning();
      this.triggerScreenShake(12, 0.6);
      this.showToast('ALERT: TITAN CLASS OVERLORD ENTERING COMBAT ZONE');

      const angle = Math.random() * Math.PI * 2;
      const dist = 600;
      const x = this.player.x + Math.cos(angle) * dist;
      const y = this.player.y + Math.sin(angle) * dist;

      const bossTier = Math.floor(this.timeSurvived / 60);
      this.boss = new Boss(this, x, y, bossTier);
      this.enemies.push(this.boss);
    }

    spawnDebris(x, y, color = '#00f3ff', count = 12, speed = 120) {
      for (let i = 0; i < count; i++) {
        const angle = Math.random() * Math.PI * 2;
        const spd = (Math.random() * 0.7 + 0.3) * speed;
        this.particles.push(new Particle(x, y, Math.cos(angle) * spd, Math.sin(angle) * spd, color, Math.random() * 0.4 + 0.2));
      }
    }

    addDamageText(x, y, text, isCrit = false, isHeal = false) {
      this.floatingTexts.push(new FloatingText(x, y, text, isCrit, isHeal));
    }

    triggerNuke() {
      audio.playExplosion(true);
      this.triggerScreenShake(15, 0.5);
      this.showToast('EMP DETONATED: ALL DRONES OBLITERATED');

      for (let i = this.enemies.length - 1; i >= 0; i--) {
        const e = this.enemies[i];
        if (!e.isBoss) {
          e.takeDamage(9999);
        } else {
          e.takeDamage(400);
        }
      }
    }

    triggerMagnet() {
      audio.playGem();
      this.showToast('HYPER-MAGNET ACTIVATED: VACUUMING ALL DATA CUBES');
      this.pickups.forEach(p => {
        p.isMagnetized = true;
      });
    }

    render() {
      this.ctx.save();
      this.ctx.setTransform(1, 0, 0, 1, 0, 0);
      this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
      this.ctx.restore();

      this.ctx.save();

      // Screen Shake translation
      if (this.shakeDuration > 0) {
        const sx = (Math.random() - 0.5) * this.shakeIntensity;
        const sy = (Math.random() - 0.5) * this.shakeIntensity;
        this.ctx.translate(sx, sy);
      }

      // Camera Offset centered on player
      let camX = 0;
      let camY = 0;
      if (this.player) {
        camX = this.width / 2 - this.player.x;
        camY = this.height / 2 - this.player.y;
      }

      // Draw Cosmic Grid & Stars Background
      this.renderBackground(camX, camY);

      // World Matrix
      this.ctx.translate(camX, camY);

      // Render Pickups
      this.pickups.forEach(p => p.render(this.ctx));

      // Render Enemies
      this.enemies.forEach(e => e.render(this.ctx));

      // Render Bullets
      this.bullets.forEach(b => b.render(this.ctx));
      this.enemyBullets.forEach(eb => eb.render(this.ctx));

      // Render Player
      if (this.player && this.player.alive) {
        this.player.render(this.ctx);
      }

      // Render Particles
      this.particles.forEach(pt => pt.render(this.ctx));

      // Render Floating Damage Numbers
      this.floatingTexts.forEach(ft => ft.render(this.ctx));

      this.ctx.restore();
    }

    renderBackground(camX, camY) {
      // Cyber Grid
      const gridSize = 100;
      const offsetX = camX % gridSize;
      const offsetY = camY % gridSize;

      this.ctx.strokeStyle = 'rgba(0, 243, 255, 0.04)';
      this.ctx.lineWidth = 1;
      this.ctx.beginPath();
      for (let x = offsetX; x < this.width; x += gridSize) {
        this.ctx.moveTo(x, 0);
        this.ctx.lineTo(x, this.height);
      }
      for (let y = offsetY; y < this.height; y += gridSize) {
        this.ctx.moveTo(0, y);
        this.ctx.lineTo(this.width, y);
      }
      this.ctx.stroke();

      // Parallax Starfield
      for (let s of this.stars) {
        const px = (s.x + camX * s.speed + this.worldSize.width) % this.width;
        const py = (s.y + camY * s.speed + this.worldSize.height) % this.height;
        this.ctx.fillStyle = s.color;
        this.ctx.fillRect(px, py, s.size, s.size);
      }
    }
  }

  // ==========================================================================
  // 6. PLAYER CONTROLLER & WEAPON ARSENAL
  // ==========================================================================
  class Player {
    constructor(game, shipConfig) {
      this.game = game;
      this.config = shipConfig;

      this.x = 0;
      this.y = 0;
      this.radius = 16;
      this.angle = -Math.PI / 2;

      // Hull & Barrier
      this.maxHp = shipConfig.maxHp;
      this.hp = this.maxHp;
      this.hpRegen = 0;
      this.maxShield = shipConfig.shield;
      this.shield = this.maxShield;
      this.shieldRegenTimer = 0;

      // Speed & Dash
      this.baseSpeed = shipConfig.speed * 60;
      this.speedMultiplier = 1.0;
      this.dashTimer = 0;
      this.dashCooldownMax = shipConfig.dashCooldown;
      this.isDashing = false;
      this.dashDuration = 0.18;
      this.dashTimeLeft = 0;
      this.invulnerableTimer = 0;

      // Stats & Multipliers
      this.attackSpeedMultiplier = 1.0;
      this.magnetRadius = 130;
      this.critChance = 0.08;
      this.critMultiplier = 1.8;

      // Weapon timers
      this.shootCooldown = 0;
      this.missileCooldown = 0;
      this.lightningCooldown = 0;
      this.cryoCooldown = 0;
      this.droneAngle = 0;
      this.droneCooldown = 0;
      this.bladeAngle = 0;

      this.alive = true;
    }

    triggerDash() {
      if (this.dashTimer > 0 || this.isDashing) return;
      this.isDashing = true;
      this.dashTimeLeft = this.dashDuration;
      this.dashTimer = this.dashCooldownMax;
      this.invulnerableTimer = this.dashDuration + 0.1;
      audio.playDash();

      // Dash trail particles
      this.game.spawnDebris(this.x, this.y, this.config.color, 16, 200);
    }

    takeDamage(amount) {
      if (this.invulnerableTimer > 0 || !this.alive) return;

      audio.playHit();
      this.game.triggerScreenShake(7, 0.2);

      // Absorb with shield first
      if (this.shield > 0) {
        if (this.shield >= amount) {
          this.shield -= amount;
          amount = 0;
        } else {
          amount -= this.shield;
          this.shield = 0;
        }
      }

      this.hp -= amount;
      this.shieldRegenTimer = 3.5; // delay shield recharge after hit
      this.invulnerableTimer = 0.25; // brief invuln frame

      if (this.hp <= 0) {
        this.hp = 0;
        this.alive = false;
        this.game.triggerGameOver();
      }
    }

    update(dt) {
      if (!this.alive) return;

      // Invulnerability tick
      if (this.invulnerableTimer > 0) {
        this.invulnerableTimer -= dt;
      }

      // Dash timers
      if (this.dashTimer > 0) {
        this.dashTimer -= dt;
      }

      let speed = this.baseSpeed * this.speedMultiplier;

      if (this.isDashing) {
        speed *= 2.8;
        this.dashTimeLeft -= dt;
        if (this.dashTimeLeft <= 0) {
          this.isDashing = false;
        }
      }

      // Movement Input: Keyboard + Touch Joystick
      let mx = 0;
      let my = 0;

      if (this.game.keys['w'] || this.game.keys['arrowup']) my -= 1;
      if (this.game.keys['s'] || this.game.keys['arrowdown']) my += 1;
      if (this.game.keys['a'] || this.game.keys['arrowleft']) mx -= 1;
      if (this.game.keys['d'] || this.game.keys['arrowright']) mx += 1;

      if (this.game.touch.active) {
        mx = this.game.touch.dirX;
        my = this.game.touch.dirY;
      }

      if (mx !== 0 || my !== 0) {
        const len = Math.hypot(mx, my);
        const normX = len > 1 ? mx / len : mx;
        const normY = len > 1 ? my / len : my;

        this.x += normX * speed * dt;
        this.y += normY * speed * dt;

        // Thruster particles
        if (Math.random() < 0.45) {
          this.game.particles.push(new Particle(
            this.x - Math.cos(this.angle) * 16,
            this.y - Math.sin(this.angle) * 16,
            -Math.cos(this.angle) * 80 + (Math.random() - 0.5) * 40,
            -Math.sin(this.angle) * 80 + (Math.random() - 0.5) * 40,
            this.config.color,
            0.2
          ));
        }
      }

      // Aiming: Mouse or Nearest Target (Auto-Aim)
      if (this.game.autoAim || this.game.touch.active) {
        const nearest = this.getNearestEnemy();
        if (nearest) {
          this.angle = Math.atan2(nearest.y - this.y, nearest.x - this.x);
        } else if (mx !== 0 || my !== 0) {
          this.angle = Math.atan2(my, mx);
        }
      } else {
        const mouseWorldX = this.x + (this.game.mouse.x - this.game.width / 2);
        const mouseWorldY = this.y + (this.game.mouse.y - this.game.height / 2);
        this.angle = Math.atan2(mouseWorldY - this.y, mouseWorldX - this.x);
      }

      // Passive HP Regen
      if (this.hpRegen > 0 && this.hp < this.maxHp) {
        this.hp = Math.min(this.maxHp, this.hp + this.hpRegen * dt);
      }

      // Shield Regen
      if (this.maxShield > 0 && this.shield < this.maxShield) {
        if (this.shieldRegenTimer > 0) {
          this.shieldRegenTimer -= dt;
        } else {
          this.shield = Math.min(this.maxShield, this.shield + 12 * dt);
        }
      }

      // Update Weapons
      this.updateWeapons(dt);
    }

    getNearestEnemy(maxRange = 800) {
      let nearest = null;
      let minDist = maxRange;
      for (const e of this.game.enemies) {
        if (!e.alive) continue;
        const d = Math.hypot(e.x - this.x, e.y - this.y);
        if (d < minDist) {
          minDist = d;
          nearest = e;
        }
      }
      return nearest;
    }

    updateWeapons(dt) {
      // 1. Plasma Blaster
      const blasterLvl = this.game.activeUpgrades['blaster_upgrade'] || 0;
      if (blasterLvl > 0) {
        this.shootCooldown -= dt;
        const fireInterval = Math.max(0.1, (0.35 - blasterLvl * 0.04) / this.attackSpeedMultiplier);
        if (this.shootCooldown <= 0) {
          this.shootCooldown = fireInterval;
          this.fireBlaster(blasterLvl);
        }
      }

      // 2. Homing Missiles
      const missileLvl = this.game.activeUpgrades['missiles'] || 0;
      if (missileLvl > 0) {
        this.missileCooldown -= dt;
        const mInterval = Math.max(0.7, (2.2 - missileLvl * 0.25) / this.attackSpeedMultiplier);
        if (this.missileCooldown <= 0) {
          this.missileCooldown = mInterval;
          this.fireMissiles(missileLvl);
        }
      }

      // 3. Void Blades (Continuous Orbit)
      const bladeLvl = this.game.activeUpgrades['blades'] || 0;
      if (bladeLvl > 0) {
        this.bladeAngle += (2.5 + bladeLvl * 0.5) * dt;
        this.checkBladeCollisions(bladeLvl);
      }

      // 4. Chain Lightning
      const lightLvl = this.game.activeUpgrades['lightning'] || 0;
      if (lightLvl > 0) {
        this.lightningCooldown -= dt;
        const lInterval = Math.max(0.8, (2.5 - lightLvl * 0.3) / this.attackSpeedMultiplier);
        if (this.lightningCooldown <= 0) {
          this.lightningCooldown = lInterval;
          this.fireChainLightning(lightLvl);
        }
      }

      // 5. Cryo EMP
      const cryoLvl = this.game.activeUpgrades['cryo'] || 0;
      if (cryoLvl > 0) {
        this.cryoCooldown -= dt;
        const cInterval = Math.max(1.8, (4.5 - cryoLvl * 0.5) / this.attackSpeedMultiplier);
        if (this.cryoCooldown <= 0) {
          this.cryoCooldown = cInterval;
          this.fireCryoPulse(cryoLvl);
        }
      }

      // 6. Support Drone
      const droneLvl = this.game.activeUpgrades['drone'] || 0;
      if (droneLvl > 0) {
        this.droneAngle += 1.8 * dt;
        this.droneCooldown -= dt;
        if (this.droneCooldown <= 0) {
          this.droneCooldown = Math.max(0.2, (0.6 - droneLvl * 0.08) / this.attackSpeedMultiplier);
          this.fireDrone(droneLvl);
        }
      }
    }

    fireBlaster(lvl) {
      audio.playLaser();
      const baseDmg = 22 + lvl * 6;
      const count = lvl >= 4 ? 4 : (lvl >= 2 ? 2 : 1);
      const spread = 0.12;

      for (let i = 0; i < count; i++) {
        const offsetAngle = (i - (count - 1) / 2) * spread;
        const bAngle = this.angle + offsetAngle;
        const isCrit = Math.random() < this.critChance;
        const dmg = isCrit ? baseDmg * this.critMultiplier : baseDmg;

        this.game.bullets.push(new Bullet(
          this.game,
          this.x + Math.cos(this.angle) * 12,
          this.y + Math.sin(this.angle) * 12,
          bAngle,
          650,
          dmg,
          this.config.color,
          isCrit
        ));
      }
    }

    fireMissiles(lvl) {
      audio.playMissile();
      const count = 1 + lvl;
      for (let i = 0; i < count; i++) {
        setTimeout(() => {
          if (!this.alive) return;
          const a = this.angle + (Math.random() - 0.5) * 1.2;
          const isCrit = Math.random() < this.critChance;
          const dmg = (45 + lvl * 15) * (isCrit ? this.critMultiplier : 1);
          this.game.bullets.push(new HomingMissile(
            this.x,
            this.y,
            a,
            dmg,
            isCrit,
            this.game
          ));
        }, i * 90);
      }
    }

    checkBladeCollisions(lvl) {
      const bladeCount = 1 + lvl;
      const radius = 65 + lvl * 6;
      for (let i = 0; i < bladeCount; i++) {
        const a = this.bladeAngle + (i * Math.PI * 2) / bladeCount;
        const bx = this.x + Math.cos(a) * radius;
        const by = this.y + Math.sin(a) * radius;
        const bladeRadius = 14;

        for (const e of this.game.enemies) {
          if (!e.alive) continue;
          if (Math.hypot(e.x - bx, e.y - by) < bladeRadius + e.radius) {
            const isCrit = Math.random() < this.critChance;
            const dmg = (30 + lvl * 10) * (isCrit ? this.critMultiplier : 1);
            e.takeDamage(dmg, isCrit);
            this.game.spawnDebris(bx, by, '#ff007f', 3, 70);
          }
        }
      }
    }

    fireChainLightning(lvl) {
      const targets = [];
      let currentPos = { x: this.x, y: this.y };
      const maxJumps = 2 + lvl;
      const jumpRange = 280;

      for (let j = 0; j < maxJumps; j++) {
        let bestTarget = null;
        let minDist = jumpRange;

        for (const e of this.game.enemies) {
          if (!e.alive || targets.includes(e)) continue;
          const d = Math.hypot(e.x - currentPos.x, e.y - currentPos.y);
          if (d < minDist) {
            minDist = d;
            bestTarget = e;
          }
        }

        if (bestTarget) {
          targets.push(bestTarget);
          currentPos = bestTarget;
        } else {
          break;
        }
      }

      if (targets.length > 0) {
        audio.playLaser();
        let prev = { x: this.x, y: this.y };
        targets.forEach((target) => {
          const isCrit = Math.random() < this.critChance;
          const dmg = (40 + lvl * 14) * (isCrit ? this.critMultiplier : 1);
          target.takeDamage(dmg, isCrit);

          // Render Electric Bolt Particle
          this.game.particles.push(new LightningBolt(prev.x, prev.y, target.x, target.y));
          prev = target;
        });
      }
    }

    fireCryoPulse(lvl) {
      audio.playDash();
      const radius = 180 + lvl * 35;
      this.game.particles.push(new ExpandingShockwave(this.x, this.y, radius, '#00f3ff'));

      for (const e of this.game.enemies) {
        if (!e.alive) continue;
        if (Math.hypot(e.x - this.x, e.y - this.y) <= radius) {
          e.takeDamage(20 + lvl * 8);
          e.slowTimer = 3.5; // slow down for 3.5 seconds
        }
      }
    }

    fireDrone(lvl) {
      const target = this.getNearestEnemy(600);
      if (!target) return;
      const droneDist = 45;
      const dx = this.x + Math.cos(this.droneAngle) * droneDist;
      const dy = this.y + Math.sin(this.droneAngle) * droneDist;
      const angleToTarget = Math.atan2(target.y - dy, target.x - dx);

      audio.playHit();
      const dmg = 18 + lvl * 5;
      this.game.bullets.push(new Bullet(dx, dy, angleToTarget, 700, dmg, '#00ff88', false));
    }

    render(ctx) {
      ctx.save();
      ctx.translate(this.x, this.y);

      // Dash Ghost effect or Invulnerability flash
      if (this.invulnerableTimer > 0 && Math.floor(Date.now() / 60) % 2 === 0) {
        ctx.globalAlpha = 0.5;
      }

      // Energy Shield Bubble if Shield > 0
      if (this.shield > 0) {
        ctx.strokeStyle = '#00f3ff';
        ctx.fillStyle = 'rgba(0, 243, 255, 0.08)';
        ctx.lineWidth = 1.8;
        ctx.beginPath();
        ctx.arc(0, 0, this.radius + 10, 0, Math.PI * 2);
        ctx.stroke();
        ctx.fill();
      }

      // Rotate Ship
      ctx.rotate(this.angle + Math.PI / 2);
      this.config.drawIcon(ctx, 0, 0, this.radius);

      ctx.restore();

      // Render Orbiting Void Blades if active
      const bladeLvl = this.game.activeUpgrades['blades'] || 0;
      if (bladeLvl > 0) {
        const bladeCount = 1 + bladeLvl;
        const radius = 65 + bladeLvl * 6;
        for (let i = 0; i < bladeCount; i++) {
          const a = this.bladeAngle + (i * Math.PI * 2) / bladeCount;
          const bx = this.x + Math.cos(a) * radius;
          const by = this.y + Math.sin(a) * radius;

          ctx.save();
          ctx.translate(bx, by);
          ctx.rotate(a + Math.PI / 2);
          ctx.fillStyle = '#ff007f';
          ctx.shadowColor = '#ff007f';
          ctx.shadowBlur = 10;
          ctx.beginPath();
          ctx.ellipse(0, 0, 16, 6, 0, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        }
      }

      // Render Support Drone
      const droneLvl = this.game.activeUpgrades['drone'] || 0;
      if (droneLvl > 0) {
        const dx = this.x + Math.cos(this.droneAngle) * 45;
        const dy = this.y + Math.sin(this.droneAngle) * 45;

        ctx.save();
        ctx.translate(dx, dy);
        ctx.fillStyle = '#00ff88';
        ctx.shadowColor = '#00ff88';
        ctx.shadowBlur = 8;
        ctx.beginPath();
        ctx.arc(0, 0, 7, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 1.5;
        ctx.stroke();
        ctx.restore();
      }
    }
  }

  // ==========================================================================
  // 7. ENEMY SYSTEM & BOSS ENGINE
  // ==========================================================================
  class Enemy {
    constructor(game, x, y, type = 'scout', isElite = false) {
      this.game = game;
      this.x = x;
      this.y = y;
      this.type = type;
      this.isElite = isElite;
      this.isBoss = false;
      this.alive = true;
      this.slowTimer = 0;

      // Type attributes
      const types = {
        scout: {
          hp: 35, speed: 130, radius: 12, color: '#00f3ff', xp: 10,
          shootRate: 0, points: 50
        },
        stalker: {
          hp: 60, speed: 175, radius: 14, color: '#ffe600', xp: 20,
          shootRate: 0, points: 100
        },
        spitter: {
          hp: 80, speed: 90, radius: 16, color: '#ff007f', xp: 30,
          shootRate: 2.2, points: 150
        },
        brute: {
          hp: 220, speed: 70, radius: 24, color: '#b5179e', xp: 60,
          shootRate: 0, points: 300
        },
        spectre: {
          hp: 110, speed: 140, radius: 15, color: '#00ffcc', xp: 45,
          shootRate: 0, points: 200
        }
      };

      const base = types[type] || types.scout;
      const waveMult = 1.0 + (this.game.timeSurvived / 120);

      this.maxHp = Math.round(base.hp * waveMult * (isElite ? 2.5 : 1));
      this.hp = this.maxHp;
      this.speed = base.speed * (isElite ? 1.15 : 1);
      this.radius = base.radius * (isElite ? 1.25 : 1);
      this.color = isElite ? '#ffaa00' : base.color;
      this.xpValue = base.xp * (isElite ? 3 : 1);
      this.points = base.points * (isElite ? 3 : 1);
      this.shootCooldown = Math.random() * 2 + 1;
      this.shootRate = base.shootRate;
      this.phaseTimer = 0;
      this.isPhased = false;
    }

    takeDamage(amount, isCrit = false) {
      if (!this.alive) return;
      if (this.isPhased) return; // Immune during phase

      this.hp -= amount;
      this.game.totalDamageDealt += amount;
      this.game.addDamageText(this.x, this.y, Math.round(amount), isCrit);

      if (this.hp <= 0) {
        this.die();
      }
    }

    die() {
      this.alive = false;
      this.game.kills++;
      this.game.addScore(this.points);
      audio.playExplosion(this.isElite || this.type === 'brute');
      this.game.spawnDebris(this.x, this.y, this.color, this.isElite ? 20 : 10, 140);

      // Drops
      this.spawnDrops();

      // Brute splits into 2 scouts
      if (this.type === 'brute') {
        for (let i = 0; i < 2; i++) {
          const split = new Enemy(this.game, this.x + (i === 0 ? -12 : 12), this.y, 'scout', false);
          split.hp = 25;
          this.game.enemies.push(split);
        }
      }
    }

    spawnDrops() {
      // XP Gem
      this.game.pickups.push(new Pickup(this.x, this.y, 'gem', this.xpValue));

      // Elite drops bonus items
      if (this.isElite || Math.random() < 0.05) {
        const r = Math.random();
        if (r < 0.4) {
          this.game.pickups.push(new Pickup(this.x + 8, this.y, 'heal', 35));
        } else if (r < 0.7) {
          this.game.pickups.push(new Pickup(this.x + 8, this.y, 'magnet', 0));
        } else {
          this.game.pickups.push(new Pickup(this.x + 8, this.y, 'nuke', 0));
        }
      }
    }

    update(dt) {
      if (!this.alive) return;

      const player = this.game.player;
      if (!player || !player.alive) return;

      // Handle slow status
      let currentSpeed = this.speed;
      if (this.slowTimer > 0) {
        this.slowTimer -= dt;
        currentSpeed *= 0.45;
      }

      // Spectre phase cloaking
      if (this.type === 'spectre') {
        this.phaseTimer += dt;
        this.isPhased = (this.phaseTimer % 4.0) > 2.5;
      }

      // Move toward player
      const dx = player.x - this.x;
      const dy = player.y - this.y;
      const dist = Math.hypot(dx, dy);

      if (dist > 0) {
        this.x += (dx / dist) * currentSpeed * dt;
        this.y += (dy / dist) * currentSpeed * dt;
      }

      // Player Collision Damage
      if (dist < this.radius + player.radius) {
        player.takeDamage(this.isElite ? 25 : 12);
        if (!this.isBoss && this.type !== 'brute') {
          this.takeDamage(999); // suicide hit
        }
      }

      // Ranged Spitter shooting
      if (this.shootRate > 0) {
        this.shootCooldown -= dt;
        if (this.shootCooldown <= 0 && dist < 550) {
          this.shootCooldown = this.shootRate;
          const a = Math.atan2(player.y - this.y, player.x - this.x);
          this.game.enemyBullets.push(new EnemyBullet(this.x, this.y, a, 240, 15));
        }
      }
    }

    render(ctx) {
      ctx.save();
      ctx.translate(this.x, this.y);

      if (this.isPhased) {
        ctx.globalAlpha = 0.25;
      }

      // Elite glow aura
      if (this.isElite) {
        ctx.strokeStyle = '#ffe600';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(0, 0, this.radius + 4, 0, Math.PI * 2);
        ctx.stroke();
      }

      // Render enemy shape
      ctx.fillStyle = this.color;
      ctx.shadowColor = this.color;
      ctx.shadowBlur = 8;

      if (this.type === 'scout') {
        ctx.beginPath();
        ctx.arc(0, 0, this.radius, 0, Math.PI * 2);
        ctx.fill();
      } else if (this.type === 'stalker') {
        ctx.beginPath();
        ctx.moveTo(0, -this.radius * 1.2);
        ctx.lineTo(this.radius, this.radius);
        ctx.lineTo(-this.radius, this.radius);
        ctx.closePath();
        ctx.fill();
      } else if (this.type === 'spitter') {
        ctx.beginPath();
        for (let i = 0; i < 5; i++) {
          const a = (i * Math.PI * 2) / 5;
          const r = i % 2 === 0 ? this.radius : this.radius * 0.6;
          const px = Math.cos(a) * r;
          const py = Math.sin(a) * r;
          i === 0 ? ctx.moveTo(px, py) : ctx.lineTo(px, py);
        }
        ctx.closePath();
        ctx.fill();
      } else if (this.type === 'brute') {
        ctx.beginPath();
        ctx.rect(-this.radius, -this.radius, this.radius * 2, this.radius * 2);
        ctx.fill();
      } else {
        ctx.beginPath();
        ctx.arc(0, 0, this.radius, 0, Math.PI * 2);
        ctx.fill();
      }

      ctx.restore();
    }
  }

  // ==========================================================================
  // 8. TITAN BOSS CLASS
  // ==========================================================================
  class Boss extends Enemy {
    constructor(game, x, y, tier = 1) {
      super(game, x, y, 'brute', false);
      this.isBoss = true;
      this.tier = tier;
      this.name = tier === 1 ? 'TITAN PROTO-OVERLORD' : `TITAN DESTROYER MK-${tier}`;
      this.maxHp = 1200 + tier * 600;
      this.hp = this.maxHp;
      this.radius = 48;
      this.speed = 65;
      this.color = '#ff003c';
      this.points = 2500 * tier;

      // Attack Pattern timers
      this.attackTimer = 0;
      this.spiralAngle = 0;
    }

    die() {
      this.game.bossesKilled++;
      this.game.triggerScreenShake(20, 0.8);
      super.die();
      this.game.showToast(`TITAN DESTROYED: ${this.name} HAS FALLEN!`);

      // Massive loot drop
      for (let i = 0; i < 15; i++) {
        const ox = (Math.random() - 0.5) * 80;
        const oy = (Math.random() - 0.5) * 80;
        this.game.pickups.push(new Pickup(this.x + ox, this.y + oy, 'gem', 100));
      }
      this.game.pickups.push(new Pickup(this.x, this.y, 'heal', 50));
      this.game.pickups.push(new Pickup(this.x + 20, this.y, 'magnet', 0));
    }

    update(dt) {
      super.update(dt);
      if (!this.alive) return;

      this.attackTimer += dt;
      this.spiralAngle += 2.5 * dt;

      // Spiral bullet barrage every 0.15s
      if (this.attackTimer >= 0.18) {
        this.attackTimer = 0;
        const count = 3;
        for (let i = 0; i < count; i++) {
          const a = this.spiralAngle + (i * Math.PI * 2) / count;
          this.game.enemyBullets.push(new EnemyBullet(this.x, this.y, a, 190, 16));
        }
      }
    }

    render(ctx) {
      ctx.save();
      ctx.translate(this.x, this.y);

      // Pulsing outer shields
      ctx.strokeStyle = '#ff003c';
      ctx.lineWidth = 3;
      ctx.shadowColor = '#ff003c';
      ctx.shadowBlur = 15;
      ctx.beginPath();
      ctx.arc(0, 0, this.radius + 8, 0, Math.PI * 2);
      ctx.stroke();

      // Boss Body
      ctx.fillStyle = '#18040d';
      ctx.beginPath();
      for (let i = 0; i < 6; i++) {
        const a = (i * Math.PI * 2) / 6;
        const px = Math.cos(a) * this.radius;
        const py = Math.sin(a) * this.radius;
        i === 0 ? ctx.moveTo(px, py) : ctx.lineTo(px, py);
      }
      ctx.closePath();
      ctx.fill();
      ctx.stroke();

      // Glowing Core
      ctx.fillStyle = '#ff0055';
      ctx.beginPath();
      ctx.arc(0, 0, 16, 0, Math.PI * 2);
      ctx.fill();

      ctx.restore();
    }
  }

  // ==========================================================================
  // 9. PROJECTILES & BULLETS
  // ==========================================================================
  class Bullet {
    constructor(...args) {
      let game, x, y, angle, speed, damage, color, isCrit;
      if (typeof args[0] === 'object' && args[0] !== null && 'enemies' in args[0]) {
        [game, x, y, angle, speed, damage, color, isCrit] = args;
      } else {
        game = window.game;
        [x, y, angle, speed, damage, color, isCrit] = args;
      }
      this.game = game || window.game;
      this.x = x;
      this.y = y;
      this.vx = Math.cos(angle) * speed;
      this.vy = Math.sin(angle) * speed;
      this.damage = damage;
      this.color = isCrit ? '#ffe600' : (color || '#00f3ff');
      this.isCrit = !!isCrit;
      this.radius = isCrit ? 5 : 3.5;
      this.alive = true;
      this.lifeTime = 1.4;
    }

    update(dt) {
      this.x += this.vx * dt;
      this.y += this.vy * dt;
      this.lifeTime -= dt;

      if (this.lifeTime <= 0) {
        this.alive = false;
        return;
      }

      // Check hits
      for (const e of this.game?.enemies || []) {
        if (!e.alive) continue;
        if (Math.hypot(e.x - this.x, e.y - this.y) <= e.radius + this.radius) {
          e.takeDamage(this.damage, this.isCrit);
          this.alive = false;
          break;
        }
      }
    }

    render(ctx) {
      ctx.save();
      ctx.translate(this.x, this.y);
      ctx.fillStyle = this.color;
      ctx.shadowColor = this.color;
      ctx.shadowBlur = 8;
      ctx.beginPath();
      ctx.arc(0, 0, this.radius, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
  }

  class HomingMissile {
    constructor(x, y, angle, damage, isCrit, game) {
      this.game = game;
      this.x = x;
      this.y = y;
      this.angle = angle;
      this.speed = 480;
      this.damage = damage;
      this.isCrit = isCrit;
      this.radius = 4;
      this.alive = true;
      this.lifeTime = 2.5;
    }

    update(dt) {
      this.lifeTime -= dt;
      if (this.lifeTime <= 0) {
        this.detonate();
        return;
      }

      // Steer toward nearest enemy
      let nearest = null;
      let minDist = 500;
      for (const e of this.game.enemies) {
        if (!e.alive) continue;
        const d = Math.hypot(e.x - this.x, e.y - this.y);
        if (d < minDist) {
          minDist = d;
          nearest = e;
        }
      }

      if (nearest) {
        const targetAngle = Math.atan2(nearest.y - this.y, nearest.x - this.x);
        let diff = targetAngle - this.angle;
        while (diff < -Math.PI) diff += Math.PI * 2;
        while (diff > Math.PI) diff -= Math.PI * 2;
        this.angle += diff * Math.min(1.0, 7.0 * dt);
      }

      this.x += Math.cos(this.angle) * this.speed * dt;
      this.y += Math.sin(this.angle) * this.speed * dt;

      // Smoke trail
      if (Math.random() < 0.6) {
        this.game.particles.push(new Particle(this.x, this.y, 0, 0, '#ff007f', 0.2));
      }

      // Direct hit
      for (const e of this.game.enemies) {
        if (!e.alive) continue;
        if (Math.hypot(e.x - this.x, e.y - this.y) <= e.radius + this.radius) {
          this.detonate();
          break;
        }
      }
    }

    detonate() {
      this.alive = false;
      audio.playExplosion(false);
      this.game.spawnDebris(this.x, this.y, '#ff007f', 12, 120);

      // Splash damage in 60px radius
      const splashRadius = 70;
      for (const e of this.game.enemies) {
        if (!e.alive) continue;
        if (Math.hypot(e.x - this.x, e.y - this.y) <= splashRadius) {
          e.takeDamage(this.damage, this.isCrit);
        }
      }
    }

    render(ctx) {
      ctx.save();
      ctx.translate(this.x, this.y);
      ctx.rotate(this.angle);
      ctx.fillStyle = '#ff007f';
      ctx.shadowColor = '#ff007f';
      ctx.shadowBlur = 8;
      ctx.beginPath();
      ctx.rect(-8, -3, 14, 6);
      ctx.fill();
      ctx.restore();
    }
  }

  class EnemyBullet {
    constructor(x, y, angle, speed, damage) {
      this.x = x;
      this.y = y;
      this.vx = Math.cos(angle) * speed;
      this.vy = Math.sin(angle) * speed;
      this.damage = damage;
      this.radius = 4;
      this.alive = true;
      this.lifeTime = 3.5;
    }

    update(dt) {
      this.x += this.vx * dt;
      this.y += this.vy * dt;
      this.lifeTime -= dt;

      if (this.lifeTime <= 0) {
        this.alive = false;
        return;
      }

      // Check player collision
      const p = window.game?.player;
      if (p && p.alive) {
        if (Math.hypot(p.x - this.x, p.y - this.y) <= p.radius + this.radius) {
          p.takeDamage(this.damage);
          this.alive = false;
        }
      }
    }

    render(ctx) {
      ctx.save();
      ctx.translate(this.x, this.y);
      ctx.fillStyle = '#ff003c';
      ctx.shadowColor = '#ff003c';
      ctx.shadowBlur = 6;
      ctx.beginPath();
      ctx.arc(0, 0, this.radius, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
  }

  // ==========================================================================
  // 10. PICKUPS & COLLECTIBLES
  // ==========================================================================
  class Pickup {
    constructor(x, y, type = 'gem', value = 10) {
      this.x = x;
      this.y = y;
      this.type = type; // 'gem', 'heal', 'nuke', 'magnet'
      this.value = value;
      this.alive = true;
      this.isMagnetized = false;
      this.floatTimer = Math.random() * Math.PI * 2;
    }

    update(dt, player) {
      this.floatTimer += dt * 3;
      if (!player || !player.alive) return;

      const d = Math.hypot(player.x - this.x, player.y - this.y);

      // Vacuum into player if inside magnet radius or magnetized
      if ((d > 0 && d <= player.magnetRadius) || this.isMagnetized) {
        const pullSpeed = this.isMagnetized ? 850 : 450;
        if (d > 0) {
          this.x += ((player.x - this.x) / d) * pullSpeed * dt;
          this.y += ((player.y - this.y) / d) * pullSpeed * dt;
        }
      }

      // Pickup collection
      if (d <= player.radius + 12) {
        this.alive = false;
        if (this.type === 'gem') {
          audio.playGem();
          player.game.addXP(this.value);
        } else if (this.type === 'heal') {
          audio.playGem();
          player.hp = Math.min(player.maxHp, player.hp + player.maxHp * 0.35);
          player.game.addDamageText(player.x, player.y, `+${Math.round(player.maxHp * 0.35)} HP`, false, true);
        } else if (this.type === 'nuke') {
          player.game.triggerNuke();
        } else if (this.type === 'magnet') {
          player.game.triggerMagnet();
        }
      }
    }

    render(ctx) {
      ctx.save();
      ctx.translate(this.x, this.y + Math.sin(this.floatTimer) * 3);

      if (this.type === 'gem') {
        const color = this.value >= 100 ? '#ffe600' : (this.value >= 30 ? '#ff007f' : '#00f3ff');
        ctx.fillStyle = color;
        ctx.shadowColor = color;
        ctx.shadowBlur = 8;
        ctx.beginPath();
        ctx.moveTo(0, -6);
        ctx.lineTo(6, 0);
        ctx.lineTo(0, 6);
        ctx.lineTo(-6, 0);
        ctx.closePath();
        ctx.fill();
      } else if (this.type === 'heal') {
        ctx.fillStyle = '#00ff88';
        ctx.shadowColor = '#00ff88';
        ctx.shadowBlur = 10;
        ctx.fillRect(-2, -7, 4, 14);
        ctx.fillRect(-7, -2, 14, 4);
      } else if (this.type === 'nuke') {
        ctx.fillStyle = '#ffaa00';
        ctx.shadowColor = '#ffaa00';
        ctx.shadowBlur = 10;
        ctx.beginPath();
        ctx.arc(0, 0, 7, 0, Math.PI * 2);
        ctx.fill();
      } else if (this.type === 'magnet') {
        ctx.fillStyle = '#00f3ff';
        ctx.shadowColor = '#00f3ff';
        ctx.shadowBlur = 10;
        ctx.beginPath();
        ctx.arc(0, 0, 7, 0, Math.PI * 2);
        ctx.fill();
      }

      ctx.restore();
    }
  }

  // ==========================================================================
  // 11. PARTICLES & VISUAL FX
  // ==========================================================================
  class Particle {
    constructor(x, y, vx, vy, color, duration = 0.3) {
      this.x = x;
      this.y = y;
      this.vx = vx;
      this.vy = vy;
      this.color = color;
      this.duration = duration;
      this.life = duration;
      this.alive = true;
    }

    update(dt) {
      this.x += this.vx * dt;
      this.y += this.vy * dt;
      this.life -= dt;
      if (this.life <= 0) {
        this.alive = false;
      }
    }

    render(ctx) {
      const alpha = Math.max(0, this.life / this.duration);
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.fillStyle = this.color;
      ctx.fillRect(this.x - 2, this.y - 2, 4, 4);
      ctx.restore();
    }
  }

  class LightningBolt {
    constructor(x1, y1, x2, y2) {
      this.x1 = x1;
      this.y1 = y1;
      this.x2 = x2;
      this.y2 = y2;
      this.life = 0.12;
      this.alive = true;
    }

    update(dt) {
      this.life -= dt;
      if (this.life <= 0) this.alive = false;
    }

    render(ctx) {
      ctx.save();
      ctx.strokeStyle = '#00ff88';
      ctx.shadowColor = '#00ff88';
      ctx.shadowBlur = 10;
      ctx.lineWidth = 2.5;

      // Draw jagged lightning line
      ctx.beginPath();
      ctx.moveTo(this.x1, this.y1);
      const midX = (this.x1 + this.x2) / 2 + (Math.random() - 0.5) * 35;
      const midY = (this.y1 + this.y2) / 2 + (Math.random() - 0.5) * 35;
      ctx.lineTo(midX, midY);
      ctx.lineTo(this.x2, this.y2);
      ctx.stroke();

      ctx.restore();
    }
  }

  class ExpandingShockwave {
    constructor(x, y, maxRadius, color = '#00f3ff') {
      this.x = x;
      this.y = y;
      this.maxRadius = maxRadius;
      this.radius = 10;
      this.color = color;
      this.life = 0.35;
      this.alive = true;
    }

    update(dt) {
      this.life -= dt;
      this.radius += (this.maxRadius / 0.35) * dt;
      if (this.life <= 0) this.alive = false;
    }

    render(ctx) {
      ctx.save();
      ctx.strokeStyle = this.color;
      ctx.shadowColor = this.color;
      ctx.shadowBlur = 12;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.arc(this.x, this.y, this.radius, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    }
  }

  class FloatingText {
    constructor(x, y, text, isCrit = false, isHeal = false) {
      this.x = x + (Math.random() - 0.5) * 16;
      this.y = y - 10;
      this.text = text;
      this.isCrit = isCrit;
      this.isHeal = isHeal;
      this.life = 0.6;
      this.alive = true;
    }

    update(dt) {
      this.y -= 45 * dt;
      this.life -= dt;
      if (this.life <= 0) this.alive = false;
    }

    render(ctx) {
      ctx.save();
      ctx.globalAlpha = Math.max(0, this.life / 0.6);
      ctx.font = this.isCrit ? '900 16px Orbitron' : '700 13px Orbitron';
      ctx.fillStyle = this.isHeal ? '#00ff88' : (this.isCrit ? '#ffe600' : '#ffffff');
      ctx.shadowColor = ctx.fillStyle;
      ctx.shadowBlur = 6;
      ctx.fillText(this.text, this.x, this.y);
      ctx.restore();
    }
  }

  // ==========================================================================
  // 12. INITIALIZE ENGINE ON DOM LOAD
  // ==========================================================================
  window.addEventListener('DOMContentLoaded', () => {
    window.game = new Game();
  });

})();
