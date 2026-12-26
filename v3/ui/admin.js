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
          if (typeof t[key] === 'string' && el.textContent!==t[key]) el.textContent = t[key];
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
        const fCtx=fxCanvas.getContext('2d');
        let width,height;
        function resizeCanvases(){
          width=fxCanvas.width=window.innerWidth;
          height=fxCanvas.height=window.innerHeight;
        }
        resizeCanvases();
        window.addEventListener('resize',resizeCanvases);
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
        function animate(snow, fx) {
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
