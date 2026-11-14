/**
 * CHROMA ARCADE: GLOBAL NAVIGATION & GAME SWITCHER ENGINE
 */
(() => {
  'use strict';

  const ARCADE_GAMES = [
    {
      id: 'survivor',
      url: 'index.html',
      name: 'Chroma Survivor',
      icon: '🛸',
      badge: 'ROGUELITE',
      storageKey: 'chroma_high_score',
      desc: 'Horde survival roguelite with 4 ship classes, 12 weapon upgrades, and titan bosses.'
    },
    {
      id: 'drift',
      url: 'drift.html',
      name: 'Cyber Drift',
      icon: '🏎️',
      badge: 'HIGHWAY RACER',
      storageKey: 'drift_high_score',
      desc: 'High-speed highway dodger with nitro boosts, cyber cops, and drift combo multipliers.'
    },
    {
      id: 'snake',
      url: 'snake.html',
      name: 'Cyber Snake 360',
      icon: '🐍',
      badge: 'ANALOG SNAKE',
      storageKey: 'snake_high_score',
      desc: 'Smooth 360° fluid analog neon snake with energy orbs, turbo boost, and laser gates.'
    },
    {
      id: 'invaders',
      url: 'invaders.html',
      name: 'Galaxy Invaders',
      icon: '👾',
      badge: 'BULLET HELL',
      storageKey: 'invaders_high_score',
      desc: 'Classic arcade space shooter reimagined with plasma lasers, EMPs, and massive alien motherships.'
    },
    {
      id: 'breakout',
      url: 'breakout.html',
      name: 'Neon Breaker',
      icon: '🧱',
      badge: 'ARKANOID',
      storageKey: 'breakout_high_score',
      desc: 'Ultra-satisfying brick breaker with multi-ball frenzies, laser paddles, and screen shake.'
    },
    {
      id: 'flap',
      url: 'flap.html',
      name: 'Cyber Flap',
      icon: '🚀',
      badge: 'DRONE FLYER',
      storageKey: 'flap_high_score',
      desc: 'One-tap vertical thruster challenge avoiding electrified laser gates and moving barriers.'
    },
    {
      id: '2048',
      url: '2048.html',
      name: 'Quantum 2048',
      icon: '🔢',
      badge: 'PUZZLE',
      storageKey: '2048_high_score',
      desc: 'Addictive neon tile merger with synthwave scale audio, combo multipliers, and undo.'
    }
  ];

  function getCurrentGameId() {
    const path = window.location.pathname;
    if (path.includes('drift.html')) return 'drift';
    if (path.includes('snake.html')) return 'snake';
    if (path.includes('invaders.html')) return 'invaders';
    if (path.includes('breakout.html')) return 'breakout';
    if (path.includes('flap.html')) return 'flap';
    if (path.includes('2048.html')) return '2048';
    return 'survivor';
  }

  function getHighScore(key) {
    try {
      const val = localStorage.getItem(key);
      return val ? JSON.parse(val) : 0;
    } catch (e) {
      return 0;
    }
  }

  function initArcadeNav() {
    const currentId = getCurrentGameId();

    // 1. Top Nav Bar
    const nav = document.createElement('header');
    nav.id = 'arcade-nav-bar';

    // Brand / Home
    const brand = document.createElement('a');
    brand.className = 'arcade-brand';
    brand.href = 'index.html';
    brand.innerHTML = `
      <span class="arcade-logo-icon">🕹️</span>
      <span class="arcade-brand-title">CHROMA ARCADE</span>
    `;
    nav.appendChild(brand);

    // Quick Switcher Pills (Horizontal)
    const linksContainer = document.createElement('div');
    linksContainer.className = 'arcade-nav-links';

    ARCADE_GAMES.forEach(g => {
      const pill = document.createElement('a');
      pill.className = `arcade-pill ${g.id === currentId ? 'active' : ''}`;
      pill.href = g.url;
      pill.innerHTML = `<span>${g.icon}</span> <span>${g.name}</span>`;
      linksContainer.appendChild(pill);
    });
    nav.appendChild(linksContainer);

    // Actions: Drawer Toggle & Fullscreen
    const actions = document.createElement('div');
    actions.className = 'arcade-nav-actions';

    const drawerBtn = document.createElement('button');
    drawerBtn.className = 'arcade-btn-icon';
    drawerBtn.id = 'btn-arcade-menu';
    drawerBtn.title = 'All 7 Games & High Scores';
    drawerBtn.innerHTML = '🎮 ROSTER';
    actions.appendChild(drawerBtn);

    const fsBtn = document.createElement('button');
    fsBtn.className = 'arcade-btn-icon';
    fsBtn.title = 'Toggle Fullscreen';
    fsBtn.innerHTML = '⛶';
    fsBtn.addEventListener('click', () => {
      if (!document.fullscreenElement) {
        document.documentElement.requestFullscreen().catch(() => {});
      } else {
        document.exitFullscreen().catch(() => {});
      }
    });
    actions.appendChild(fsBtn);

    nav.appendChild(actions);
    document.body.prepend(nav);

    // 2. Full Drawer Modal
    const drawer = document.createElement('div');
    drawer.id = 'arcade-drawer';
    drawer.innerHTML = `
      <div class="drawer-header">
        <h2 class="drawer-title">CYBER ARCADE VAULT</h2>
        <div class="drawer-sub">Select any game to deploy instantly. All progress is saved locally.</div>
      </div>
      <div class="drawer-games-grid">
        ${ARCADE_GAMES.map(g => {
          const score = getHighScore(g.storageKey);
          const isAct = g.id === currentId;
          return `
            <a href="${g.url}" class="drawer-card ${isAct ? 'active-card' : ''}">
              <span class="drawer-card-badge">${g.badge}</span>
              <div class="drawer-card-icon">${g.icon}</div>
              <div class="drawer-card-name">${g.name}</div>
              <div class="drawer-card-desc">${g.desc}</div>
              <div class="drawer-card-footer">
                <span>BEST: <strong>${Number(score).toLocaleString()}</strong></span>
                <span>${isAct ? 'CURRENTLY PLAYING ▶' : 'PLAY NOW →'}</span>
              </div>
            </a>
          `;
        }).join('')}
      </div>
    `;
    document.body.appendChild(drawer);

    drawerBtn.addEventListener('click', () => {
      drawer.classList.toggle('active');
      drawerBtn.innerHTML = drawer.classList.contains('active') ? '✖ CLOSE' : '🎮 ROSTER';
    });
  }

  if (document.readyState === 'loading') {
    window.addEventListener('DOMContentLoaded', initArcadeNav);
  } else {
    initArcadeNav();
  }
})();
