(function () {
      const CIRCUMFERENCE_270 = 452.39; // 2 * pi * 96 * (270 / 360)
      const state = {
        lang: 'tr',
        mode: 'gaming', // 'gaming' | 'everyday' | 'idle'
        everydayTotal: 10800, // 03:00:00
        everydayLeft: 7680,   // 02:08:00 (71.1% -> 72%)
        gamingTotal: 7200,    // 02:00:00
        gamingLeft: 5880,     // 01:38:00 (81.6% -> 82%)
        gamingElapsed: 1320,  // 00:22:00
        startupOn: true,
        snowOn: localStorage.snow !== 'off',
        reqCategory: 'gaming',
        reqMinutes: 15
      };

      const i18n = {
        tr: {
          snow: 'Kar',
          updates: 'Güncellemeler',
          exit: 'Çıkış',
          everydayTitle: 'Normal kullanım',
          gamingTitle: 'Oyun',
          timeLeft: 'KALAN SÜRE',
          usedToday: 'Bugün kullanılan süre',
          resetsMidnight: 'Her gece 00.00’da yenilenir',
          startWindows: 'Windows ile başlat',
          remoteControl: 'Uzaktan yönetim',
          requestTime: 'Ek süre iste',
          requestDesc: 'Yöneticiye kategori ve süre seçerek talep gönderin.',
          remoteDesc: 'Yönetici panelinden bu bilgisayara bağlanmak için bilgileri kullanın.',
          localIp: 'Yerel IP',
          deviceCode: 'Cihaz kodu',
          cancel: 'Vazgeç',
          sendRequest: 'Talep gönder',
          close: 'Tamam',
          modeGaming: 'Oyun modu',
          modeEveryday: 'Takip aktif',
          modeIdle: 'Boşta',
          statusGaming: 'Oyun modu · Normal kullanım sayacı duraklatıldı',
          statusEveryday: 'Takip aktif · Oyun sayacı beklemede',
          statusIdle: 'Boşta · Tüm sayaçlar duraklatıldı',
          leftSuffix: (p) => `%${p} kaldı`,
          todayPrefix: (t) => `Bugün · ${t}`,
          elapsedPrefix: (t) => `Geçen süre · ${t}`,
          toastSent: (m) => `${m} dakikalık ek süre talebi gönderildi.`,
          toastUpToDate: 'PC Guardian v1.8.1 güncel.'
        },
        en: {
          snow: 'Snow',
          updates: 'Updates',
          exit: 'Exit',
          everydayTitle: 'Everyday use',
          gamingTitle: 'Gaming',
          timeLeft: 'TIME LEFT',
          usedToday: 'Used today',
          resetsMidnight: 'Resets at midnight',
          startWindows: 'Start with Windows',
          remoteControl: 'Remote control',
          requestTime: 'Request time',
          requestDesc: 'Choose a category and duration to notify the administrator.',
          remoteDesc: 'Use these details to connect from the administrator panel.',
          localIp: 'Local IP',
          deviceCode: 'Device code',
          cancel: 'Cancel',
          sendRequest: 'Send request',
          close: 'Done',
          modeGaming: 'Gaming',
          modeEveryday: 'Tracking',
          modeIdle: 'Idle',
          statusGaming: 'Gaming · Everyday timer paused',
          statusEveryday: 'Tracking · Game timer on standby',
          statusIdle: 'Idle · All timers paused',
          leftSuffix: (p) => `${p}% left`,
          todayPrefix: (t) => `Today · ${t}`,
          elapsedPrefix: (t) => `Elapsed · ${t}`,
          toastSent: (m) => `Requested ${m} extra minutes.`,
          toastUpToDate: 'PC Guardian v1.8.1 is up to date.'
        }
      };

      function fmtClock(sec) {
        const s = Math.max(0, Math.floor(sec));
        const h = String(Math.floor(s / 3600)).padStart(2, '0');
        const m = String(Math.floor((s % 3600) / 60)).padStart(2, '0');
        const r = String(s % 60).padStart(2, '0');
        return `${h}:${m}:${r}`;
      }

      function buildTicks(groupId, activeColor, inactiveColor, fraction) {
        const g = document.getElementById(groupId);
        if (!g) return;
        const key = activeColor + ':' + Math.floor(fraction * 60);
        if (g.dataset.ticks === key) return;
        g.dataset.ticks = key;
        g.replaceChildren();
        const total = 60;
        for (let i = 0; i <= total; i++) {
          const deg = 135 + (270 * i) / total;
          const rad = (deg * Math.PI) / 180;
          const inner = i % 5 === 0 ? 109 : 112;
          const outer = i % 5 === 0 ? 119 : 116;
          const x1 = 130 + inner * Math.cos(rad);
          const y1 = 130 + inner * Math.sin(rad);
          const x2 = 130 + outer * Math.cos(rad);
          const y2 = 130 + outer * Math.sin(rad);
          const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
          line.setAttribute('x1', x1.toFixed(1));
          line.setAttribute('y1', y1.toFixed(1));
          line.setAttribute('x2', x2.toFixed(1));
          line.setAttribute('y2', y2.toFixed(1));
          line.setAttribute('stroke', i / total <= fraction ? activeColor : inactiveColor);
          line.setAttribute('stroke-width', i % 5 === 0 ? '2' : '1.2');
          line.setAttribute('stroke-linecap', 'round');
          g.appendChild(line);
        }
      }

      function updateDial(arcId, knobId, ticksId, fraction, activeColor, inactiveColor) {
        const clamped = Math.max(0, Math.min(1, fraction));
        const arc = document.getElementById(arcId);
        const knob = document.getElementById(knobId);
        if (arc) {
          arc.style.strokeDashoffset = (CIRCUMFERENCE_270 * (1 - clamped)).toFixed(2);
        }
        if (knob) {
          const angleDeg = -135 + 270 * clamped;
          knob.style.transform = `rotate(${angleDeg}deg)`;
        }
        buildTicks(ticksId, activeColor, inactiveColor, clamped);
      }

      function render() {
        const t = i18n[state.lang];
        document.documentElement.lang = state.lang;
        document.getElementById('lang-label').textContent = state.lang.toUpperCase();

        document.querySelectorAll('[data-i18n]').forEach((el) => {
          const key = el.getAttribute('data-i18n');
          if (typeof t[key] === 'string') el.textContent = t[key];
        });

        const evFrac = state.everydayLeft / Math.max(1,state.everydayTotal);
        const gmFrac = state.gamingLeft / Math.max(1,state.gamingTotal);

        document.getElementById('everyday-pct-badge').textContent = t.leftSuffix(Math.ceil(evFrac * 100));
        document.getElementById('gaming-pct-badge').textContent = t.leftSuffix(Math.ceil(gmFrac * 100));
        document.getElementById('everyday-clock').textContent = fmtClock(state.everydayLeft);
        document.getElementById('gaming-clock').textContent = fmtClock(state.gamingLeft);
        document.getElementById('everyday-limit').textContent = t.todayPrefix(fmtClock(state.everydayTotal));
        document.getElementById('gaming-limit').textContent = t.todayPrefix(fmtClock(state.gamingTotal));
        document.getElementById('everyday-used').textContent = fmtClock(state.everydayTotal - state.everydayLeft);
        document.getElementById('gaming-elapsed').textContent = t.elapsedPrefix(fmtClock(state.gamingElapsed));

        updateDial('everyday-arc', 'everyday-knob', 'everyday-ticks', evFrac, '#5EE7C3', '#293951');
        updateDial('gaming-arc', 'gaming-knob', 'gaming-ticks', gmFrac, '#B7A1FF', '#35315E');

        const SEC_CIRC = 477.52;
        const evSecRing = document.getElementById('everyday-sec-ring');
        const gmSecRing = document.getElementById('gaming-sec-ring');
        if (evSecRing) {
          const secFrac = (state.everydayLeft % 60) / 60;
          evSecRing.style.strokeDashoffset = (SEC_CIRC * (1 - secFrac)).toFixed(2);
          evSecRing.style.opacity = state.mode === 'everyday' ? '0.65' : '0.18';
        }
        if (gmSecRing) {
          const secFrac = (state.gamingLeft % 60) / 60;
          gmSecRing.style.strokeDashoffset = (SEC_CIRC * (1 - secFrac)).toFixed(2);
          gmSecRing.style.opacity = state.mode === 'gaming' ? '0.72' : '0.18';
        }

        const cardEv = document.getElementById('card-everyday');
        const cardGm = document.getElementById('card-gaming');
        const badge = document.getElementById('header-status-badge');
        const dot = document.getElementById('header-status-dot');
        const badgeText = document.getElementById('header-status-text');
        const statusLine = document.getElementById('status-line-text');

        cardEv.classList.remove('border-primary', 'card-pulse-mint', 'border-outline');
        cardGm.classList.remove('border-secondary', 'card-pulse-lilac', 'border-outline');

        if (state.mode === 'everyday') {
          cardEv.classList.add('border-primary', 'card-pulse-mint');
          cardGm.classList.add('border-outline');
          badge.className = 'inline-flex items-center gap-gutter-sm px-3.5 py-2 rounded-full bg-primary-container text-on-primary-container font-label text-label-md transition-colors duration-state-change ease-state-change';
          dot.className = 'w-2 h-2 rounded-full bg-primary dot-pulse';
          badgeText.textContent = t.modeEveryday;
          statusLine.textContent = t.statusEveryday;
          statusLine.className = 'font-body text-body-md text-primary';
        } else if (state.mode === 'gaming') {
          cardGm.classList.add('border-secondary', 'card-pulse-lilac');
          cardEv.classList.add('border-outline');
          badge.className = 'inline-flex items-center gap-gutter-sm px-3.5 py-2 rounded-full bg-secondary-container text-on-secondary-container font-label text-label-md transition-colors duration-state-change ease-state-change';
          dot.className = 'w-2 h-2 rounded-full bg-secondary dot-pulse';
          badgeText.textContent = t.modeGaming;
          statusLine.textContent = t.statusGaming;
          statusLine.className = 'font-body text-body-md text-secondary';
        } else {
          cardEv.classList.add('border-outline');
          cardGm.classList.add('border-outline');
          badge.className = 'inline-flex items-center gap-gutter-sm px-3.5 py-2 rounded-full bg-tertiary-container text-on-tertiary-container font-label text-label-md transition-colors duration-state-change ease-state-change';
          dot.className = 'w-2 h-2 rounded-full bg-tertiary';
          badgeText.textContent = t.modeIdle;
          statusLine.textContent = t.statusIdle;
          statusLine.className = 'font-body text-body-md text-tertiary';
        }

        document.querySelectorAll('.sim-mode-btn').forEach((btn) => {
          const m = btn.getAttribute('data-sim-mode');
          if (m === state.mode) {
            if (m === 'everyday') {
              btn.className = 'sim-mode-btn px-2.5 py-1 rounded-full font-label text-label-md bg-primary-container text-on-primary-container transition-colors duration-state-change';
            } else if (m === 'gaming') {
              btn.className = 'sim-mode-btn px-2.5 py-1 rounded-full font-label text-label-md bg-secondary-container text-on-secondary-container transition-colors duration-state-change';
            } else {
              btn.className = 'sim-mode-btn px-2.5 py-1 rounded-full font-label text-label-md bg-tertiary-container text-on-tertiary-container transition-colors duration-state-change';
            }
          } else {
            btn.className = 'sim-mode-btn px-2.5 py-1 rounded-full font-label text-label-md text-on-surface-variant hover:text-on-surface transition-colors duration-state-change';
          }
        });
      }

      function showToast(msg) {
        const toast = document.getElementById('toast');
        document.getElementById('toast-text').textContent = msg;
        toast.hidden = false;
        clearTimeout(window.__toastTimer);
        window.__toastTimer = setTimeout(() => { toast.hidden = true; }, 2800);
      }

      window.mount({state,render,showToast,fmtClock});
      const prefersReducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      const snowCanvas = document.getElementById('snow-canvas');
      const fxCanvas = document.getElementById('fx-canvas');
      const btnSnow = document.getElementById('btn-snow');

      function updateSnowBtn() {
        if (!btnSnow) return;
        btnSnow.setAttribute('aria-pressed', String(state.snowOn));
        if (state.snowOn) {
          btnSnow.className = 'inline-flex items-center justify-center gap-gutter-xs px-3 py-2 rounded bg-primary-container text-on-primary-container border border-primary font-label text-label-md transition-colors duration-state-change ease-state-change hover:opacity-90 active:scale-95 focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary';
        } else {
          btnSnow.className = 'inline-flex items-center justify-center gap-gutter-xs px-3 py-2 rounded bg-surface-container-high text-on-surface-variant border border-outline font-label text-label-md transition-colors duration-state-change ease-state-change hover:bg-surface-container-highest active:scale-95 focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary';
        }
      }

      updateSnowBtn();
      if (btnSnow) {
        btnSnow.addEventListener('click', () => {
          state.snowOn = !state.snowOn; localStorage.snow=state.snowOn?'on':'off'; window.dispatchEvent(new Event('snowchange'));
          updateSnowBtn();
        });
      }

      if (snowCanvas && fxCanvas) {
        const sCtx = snowCanvas.getContext('2d');
        const fCtx = fxCanvas.getContext('2d');
        let width = window.innerWidth;
        let height = window.innerHeight;
        let dpr = 1;

        function resizeCanvases() {
          width = window.innerWidth;
          height = window.innerHeight;
          dpr = 1;
          [snowCanvas, fxCanvas].forEach((c) => {
            c.width = Math.floor(width * dpr);
            c.height = Math.floor(height * dpr);
            c.style.width = `${width}px`;
            c.style.height = `${height}px`;
          });
          sCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
          fCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
        }
        resizeCanvases();
        window.addEventListener('resize', resizeCanvases);

        // Snowflakes
        const flakeCount = Math.min(90, Math.max(48, Math.floor((width * height) / 16000)));
        const flakes = Array.from({ length: flakeCount }, () => ({
          x: Math.random() * width,
          y: Math.random() * height,
          r: 1.1 + Math.random() * 2.4,
          vy: 0.45 + Math.random() * 0.95,
          vx: (Math.random() - 0.5) * 0.35,
          swayPhase: Math.random() * Math.PI * 2,
          swaySpeed: 0.012 + Math.random() * 0.02,
          alpha: 0.25 + Math.random() * 0.55,
          tint: Math.random() > 0.78 ? '#A1FFE2' : (Math.random() > 0.65 ? '#E8DEFF' : '#F2F6FF')
        }));

        // Click ripples & particles
        const ripples = [];
        const particles = [];

        function getModeAccent() {
          if (state.mode === 'everyday') return '#5EE7C3';
          if (state.mode === 'gaming') return '#B7A1FF';
          return '#FFC270';
        }

        function spawnClickBurst(x, y) {
          if (prefersReducedMotion) return;
          const accent = getModeAccent();
          ripples.push({
            x,
            y,
            r: 4,
            maxR: 46,
            alpha: 0.8,
            color: accent
          });
          const count = 14;
          for (let i = 0; i < count; i++) {
            const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.35;
            const speed = 1.6 + Math.random() * 2.8;
            particles.push({
              x,
              y,
              vx: Math.cos(angle) * speed,
              vy: Math.sin(angle) * speed,
              size: 1.6 + Math.random() * 2.2,
              alpha: 1,
              decay: 0.024 + Math.random() * 0.018,
              color: i % 3 === 0 ? '#F2F6FF' : accent,
              isStar: i % 4 === 0
            });
          }
        }

        document.addEventListener('pointerdown', (e) => {
          spawnClickBurst(e.clientX, e.clientY);
        });

        function drawCrystal(ctx, x, y, size, alpha, color) {
          ctx.save();
          ctx.globalAlpha = alpha;
          ctx.strokeStyle = color;
          ctx.lineWidth = 1.3;
          ctx.translate(x, y);
          for (let k = 0; k < 3; k++) {
            ctx.beginPath();
            ctx.moveTo(-size, 0);
            ctx.lineTo(size, 0);
            ctx.stroke();
            ctx.rotate(Math.PI / 3);
          }
          ctx.restore();
        }

        // Dialog Snowfall Layers (snow inside open modal windows)
        const dialogSnowLayers = Array.from(document.querySelectorAll('dialog')).map((dlg) => {
          const cvs = document.createElement('canvas');
          cvs.className = 'dialog-snow-canvas';
          cvs.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:0;';
          cvs.setAttribute('aria-hidden', 'true');
          dlg.prepend(cvs);
          const dFlakes = Array.from({ length: 28 }, () => ({
            x: Math.random() * 440,
            y: Math.random() * 380,
            r: 1.0 + Math.random() * 1.9,
            vy: 0.45 + Math.random() * 0.85,
            vx: (Math.random() - 0.5) * 0.3,
            swayPhase: Math.random() * Math.PI * 2,
            alpha: 0.28 + Math.random() * 0.5,
            tint: Math.random() > 0.72 ? '#A1FFE2' : '#F2F6FF'
          }));
          return { dlg, cvs, ctx: cvs.getContext('2d'), flakes: dFlakes };
        });

        function animate(snow, fx) {
          if (snow) {
          // Snow layer
          sCtx.clearRect(0, 0, width, height);
          if (state.snowOn && !prefersReducedMotion) {
            for (let i = 0; i < flakes.length; i++) {
              const f = flakes[i];
              f.swayPhase += f.swaySpeed;
              f.x += f.vx + Math.sin(f.swayPhase) * 0.35;
              f.y += f.vy * 3;

              if (f.y > height + 8) {
                f.y = -8;
                f.x = Math.random() * width;
              }
              if (f.x > width + 8) f.x = -8;
              if (f.x < -8) f.x = width + 8;

              sCtx.globalAlpha = f.alpha;
              sCtx.fillStyle = f.tint;
              sCtx.beginPath();
              sCtx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
              sCtx.fill();
            }
            sCtx.globalAlpha = 1;
          }

          // Open dialog snowfall
          for (let d = 0; d < dialogSnowLayers.length; d++) {
            const layer = dialogSnowLayers[d];
            if (!layer.dlg.open) continue;
            const dw = layer.dlg.clientWidth || 420;
            const dh = layer.dlg.clientHeight || 320;
            if (layer.cvs.width !== Math.floor(dw * dpr) || layer.cvs.height !== Math.floor(dh * dpr)) {
              layer.cvs.width = Math.floor(dw * dpr);
              layer.cvs.height = Math.floor(dh * dpr);
              layer.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            }
            const dCtx = layer.ctx;
            dCtx.clearRect(0, 0, dw, dh);
            if (state.snowOn && !prefersReducedMotion) {
              for (let j = 0; j < layer.flakes.length; j++) {
                const df = layer.flakes[j];
                df.swayPhase += 0.018;
                df.x += df.vx + Math.sin(df.swayPhase) * 0.28;
                df.y += df.vy * 3;
                if (df.y > dh + 6) { df.y = -6; df.x = Math.random() * dw; }
                if (df.x > dw + 6) df.x = -6;
                if (df.x < -6) df.x = dw + 6;
                dCtx.globalAlpha = df.alpha;
                dCtx.fillStyle = df.tint;
                dCtx.beginPath();
                dCtx.arc(df.x, df.y, df.r, 0, Math.PI * 2);
                dCtx.fill();
              }
              dCtx.globalAlpha = 1;
            }
          }

          // Click FX layer
          }
          if (!fx) return;
          fCtx.clearRect(0, 0, width, height);
          for (let i = ripples.length - 1; i >= 0; i--) {
            const rp = ripples[i];
            rp.r += (rp.maxR - rp.r) * 0.14;
            rp.alpha -= 0.032;
            if (rp.alpha <= 0.01) {
              ripples.splice(i, 1);
              continue;
            }
            fCtx.save();
            fCtx.globalAlpha = rp.alpha;
            fCtx.strokeStyle = rp.color;
            fCtx.lineWidth = 1.6;
            fCtx.beginPath();
            fCtx.arc(rp.x, rp.y, rp.r, 0, Math.PI * 2);
            fCtx.stroke();
            fCtx.restore();
          }

          for (let i = particles.length - 1; i >= 0; i--) {
            const p = particles[i];
            p.x += p.vx;
            p.y += p.vy;
            p.vx *= 0.94;
            p.vy = p.vy * 0.94 + 0.03;
            p.alpha -= p.decay;
            if (p.alpha <= 0.01) {
              particles.splice(i, 1);
              continue;
            }
            if (p.isStar) {
              drawCrystal(fCtx, p.x, p.y, p.size * 1.6, p.alpha, p.color);
            } else {
              fCtx.save();
              fCtx.globalAlpha = p.alpha;
              fCtx.fillStyle = p.color;
              fCtx.beginPath();
              fCtx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
              fCtx.fill();
              fCtx.restore();
            }
          }

        }

        window.manageEffects(state, animate, ripples, particles, prefersReducedMotion);
      }
    })();
