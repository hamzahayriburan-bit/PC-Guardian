(function () {
      const CIRCUMFERENCE_270 = 452.39;
      const SEC_CIRC = 477.52;

      const state = {
        lang: 'tr',
        activeCat: 'everyday',
        snowOn: localStorage.snow !== 'off',
        startupOn: true,
        pendingReqMin: 15,
        hasPendingReq: true,
        budgets: {
          everyday: {
            total: 10800,   // 03:00:00 (180 min)
            left: 7680,     // 02:08:00
            extraMin: 15,
            deductedSec: 900,
            usedSec: 3120
          },
          gaming: {
            total: 7200,    // 02:00:00 (120 min)
            left: 5880,     // 01:38:00
            extraMin: 0,
            deductedSec: 0,
            usedSec: 1320
          }
        }
      };

      const i18n = {
        tr: {
          adminBadge: 'YÖNETİCİ',
          snow: 'Kar',
          updates: 'Güncellemeler',
          connected: 'Bağlı',
          startReconnect: 'Windows ile başlat ve yeniden bağlan',
          everydayTitle: 'Normal kullanım',
          gamingTitle: 'Oyun',
          timeLeft: 'KALAN SÜRE',
          timeRequest: 'SÜRE TALEBİ',
          reqPending: 'Bekliyor',
          reqHandled: 'Yanıtlandı',
          message: 'Mesaj',
          decline: 'Reddet',
          noPendingReq: 'Bekleyen süre talebi yok.',
          simReq: 'Yeni talep simüle et',
          todayOnly: 'Yalnızca bugün',
          quickAddLabel: 'Hızlı ekle · Yalnızca bugün',
          addToday: 'Bugün ekle',
          deductToday: 'Bugün düş',
          recurringLabel: 'Yinelenen değişiklik · Her gün',
          changeDailyLimit: 'Günlük limiti değiştir',
          resetsMidnightNote: 'Ek süreler ve kesintiler gece yarısı sıfırlanır.',
          usageHistory: 'Kullanım geçmişi',
          signOut: 'Çıkış',
          refreshNote: '2 saniyede bir yenilenir.',
          limitDesc: 'Seçili kategori için yeni günlük süreyi dakika cinsinden belirleyin.',
          cancel: 'Vazgeç',
          saveLimit: 'Limiti kaydet',
          sendMsgTitle: 'İstemciye mesaj gönder',
          sendMsgBtn: 'Mesajı gönder',
          colDate: 'Tarih',
          close: 'Tamam',
          enterMinutes: 'Dakika girin · 1 – 1440',
          leftSuffix: (p) => `%${p} kaldı`,
          approveLabel: (m) => `${m} dk onayla`,
          connSummary: (g) => `Bağlı · Oyun kalan ${g}`,
          line1: (daily, extra) => `Günlük ${daily} dk · Ek +${extra} dk`,
          line2: (ded, used) => `Düşülen ${ded} · Kullanılan ${used}`,
          toastApproved: (m) => `${m} dakikalık talep onaylandı.`,
          toastDeclined: 'Süre talebi reddedildi.',
          toastAdded: (m) => `Bugün için +${m} dk eklendi.`,
          toastDeducted: (m) => `Bugün için -${m} dk düşüldü.`,
          toastLimitSaved: (m) => `Günlük limit ${m} dk olarak güncellendi.`,
          toastMsgSent: 'Mesaj istemci bilgisayara gönderildi.',
          toastUpToDate: 'PC Guardian v1.8.1 güncel.'
        },
        en: {
          adminBadge: 'ADMIN',
          snow: 'Snow',
          updates: 'Updates',
          connected: 'Connected',
          startReconnect: 'Start with Windows and reconnect',
          everydayTitle: 'Everyday use',
          gamingTitle: 'Gaming',
          timeLeft: 'TIME LEFT',
          timeRequest: 'TIME REQUEST',
          reqPending: 'Pending',
          reqHandled: 'Handled',
          message: 'Message',
          decline: 'Decline',
          noPendingReq: 'No pending time requests.',
          simReq: 'Simulate new request',
          todayOnly: 'Today only',
          quickAddLabel: 'Quick add · Today only',
          addToday: 'Add today',
          deductToday: 'Deduct today',
          recurringLabel: 'Recurring change · Every day',
          changeDailyLimit: 'Change daily limit',
          resetsMidnightNote: 'Extra time and deductions reset at midnight.',
          usageHistory: 'Usage history',
          signOut: 'Sign out',
          refreshNote: 'Refreshes every 2 seconds.',
          limitDesc: 'Set a new daily recurring limit in minutes for the selected category.',
          cancel: 'Cancel',
          saveLimit: 'Save limit',
          sendMsgTitle: 'Send message to client',
          sendMsgBtn: 'Send message',
          colDate: 'Date',
          close: 'Done',
          enterMinutes: 'Enter minutes · 1 – 1440',
          leftSuffix: (p) => `${p}% left`,
          approveLabel: (m) => `Approve ${m} min`,
          connSummary: (g) => `Connected · Gaming left ${g}`,
          line1: (daily, extra) => `Daily ${daily} min · Extra +${extra} min`,
          line2: (ded, used) => `Deducted ${ded} · Used ${used}`,
          toastApproved: (m) => `Approved ${m} min request.`,
          toastDeclined: 'Time request declined.',
          toastAdded: (m) => `Added +${m} min for today.`,
          toastDeducted: (m) => `Deducted -${m} min for today.`,
          toastLimitSaved: (m) => `Daily limit updated to ${m} min.`,
          toastMsgSent: 'Message sent to client PC.',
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

      function render() {
        const t = i18n[state.lang];
        document.documentElement.lang = state.lang;
        document.getElementById('lang-label').textContent = state.lang.toUpperCase();

        document.querySelectorAll('[data-i18n]').forEach((el) => {
          const key = el.getAttribute('data-i18n');
          if (typeof t[key] === 'string') el.textContent = t[key];
        });

        const minInput = document.getElementById('input-minutes');
        if (minInput) minInput.placeholder = t.enterMinutes;

        const isEv = state.activeCat === 'everyday';
        const b = state.budgets[state.activeCat];
        const frac = Math.max(0, Math.min(1, b.left / Math.max(1, b.left+b.usedSec)));

        // Category tab styles
        document.querySelectorAll('.admin-cat-tab').forEach((btn) => {
          const cat = btn.getAttribute('data-admin-cat');
          if (cat === state.activeCat) {
            btn.className = cat === 'everyday'
              ? 'admin-cat-tab px-3 py-2 rounded font-label text-label-lg bg-primary-container text-on-primary-container transition-colors duration-state-change ease-state-change'
              : 'admin-cat-tab px-3 py-2 rounded font-label text-label-lg bg-secondary-container text-on-secondary-container transition-colors duration-state-change ease-state-change';
          } else {
            btn.className = 'admin-cat-tab px-3 py-2 rounded font-label text-label-lg text-on-surface-variant hover:text-on-surface transition-colors duration-state-change ease-state-change';
          }
        });

        // Dial colors & readouts
        const activeColor = isEv ? '#5EE7C3' : '#B7A1FF';
        const inactiveColor = isEv ? '#293951' : '#35315E';
        const arc = document.getElementById('admin-arc');
        const knob = document.getElementById('admin-knob');
        const knobOuter = document.getElementById('admin-knob-outer');
        const secRing = document.getElementById('admin-sec-ring');
        const clockEl = document.getElementById('admin-clock');
        const headingEl = document.getElementById('controls-cat-heading');

        arc.setAttribute('stroke', isEv ? 'url(#adminMintGrad)' : 'url(#adminLilacGrad)');
        arc.setAttribute('class', isEv ? 'dial-arc gauge-glow-mint' : 'dial-arc gauge-glow-lilac');
        arc.style.strokeDashoffset = (CIRCUMFERENCE_270 * (1 - frac)).toFixed(2);
        knob.style.transform = `rotate(${(-135 + 270 * frac).toFixed(2)}deg)`;
        knobOuter.setAttribute('fill', activeColor);
        secRing.setAttribute('stroke', activeColor);
        secRing.style.strokeDashoffset = (SEC_CIRC * (1 - (b.left % 60) / 60)).toFixed(2);
        buildTicks('admin-ticks', activeColor, inactiveColor, frac);

        clockEl.textContent = fmtClock(b.left);
        clockEl.className = 'font-display text-display-lg-mobile md:text-display-lg text-on-surface tabular-nums mt-1';
        headingEl.textContent = isEv ? t.everydayTitle : t.gamingTitle;
        headingEl.className = isEv
          ? 'font-headline text-headline-lg text-primary'
          : 'font-headline text-headline-lg text-secondary';

        document.getElementById('admin-pct').textContent = t.leftSuffix(Math.ceil(frac * 100));
        document.getElementById('conn-summary-text').textContent = t.connSummary(fmtClock(state.budgets.gaming.left));
        document.getElementById('admin-summary-line1').textContent = t.line1(Math.round(b.total / 60), b.extraMin);
        document.getElementById('admin-summary-line2').textContent = t.line2(fmtClock(b.deductedSec), fmtClock(b.usedSec));
        document.getElementById('approve-req-label').textContent = t.approveLabel(state.pendingReqMin);

        // Request section visibility
        document.getElementById('req-actions-row').hidden = !state.hasPendingReq;
        document.getElementById('req-empty-row').hidden = state.hasPendingReq;
        const reqPill = document.getElementById('req-status-pill');
        if (state.hasPendingReq) {
          reqPill.textContent = t.reqPending;
          reqPill.className = 'font-label text-label-md text-on-tertiary-container bg-tertiary-container px-2.5 py-0.5 rounded-full';
        } else {
          reqPill.textContent = t.reqHandled;
          reqPill.className = 'font-label text-label-md text-on-primary-container bg-primary-container px-2.5 py-0.5 rounded-full';
        }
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

        const ripples = [];
        const particles = [];

        function getModeAccent() {
          return state.activeCat === 'everyday' ? '#5EE7C3' : '#B7A1FF';
        }

        function spawnClickBurst(x, y) {
          if (prefersReducedMotion) return;
          const accent = getModeAccent();
          ripples.push({ x, y, r: 4, maxR: 46, alpha: 0.8, color: accent });
          const count = 14;
          for (let i = 0; i < count; i++) {
            const angle = (Math.PI * 2 * i) / count + (Math.random() - 0.5) * 0.35;
            const speed = 1.6 + Math.random() * 2.8;
            particles.push({
              x, y,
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
          sCtx.clearRect(0, 0, width, height);
          if (state.snowOn && !prefersReducedMotion) {
            for (let i = 0; i < flakes.length; i++) {
              const f = flakes[i];
              f.swayPhase += f.swaySpeed;
              f.x += f.vx + Math.sin(f.swayPhase) * 0.35;
              f.y += f.vy * 3;

              if (f.y > height + 8) { f.y = -8; f.x = Math.random() * width; }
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

          }
          if (!fx) return;
          fCtx.clearRect(0, 0, width, height);
          for (let i = ripples.length - 1; i >= 0; i--) {
            const rp = ripples[i];
            rp.r += (rp.maxR - rp.r) * 0.14;
            rp.alpha -= 0.032;
            if (rp.alpha <= 0.01) { ripples.splice(i, 1); continue; }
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
            if (p.alpha <= 0.01) { particles.splice(i, 1); continue; }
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
