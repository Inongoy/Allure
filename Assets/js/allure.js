/* =========================================================================
   ALLURE — motion primitives
   The five signature moments, and nothing else. Everything degrades to a
   legible, navigable page if this file never loads.
   ========================================================================= */

/* Clickjacking guard. GitHub Pages cannot send X-Frame-Options or a real CSP
   frame-ancestors header (and frame-ancestors is ignored inside a <meta> CSP), so
   if this page is ever loaded inside a frame we defend in JS: break out of a
   same-origin framer, and if a cross-origin framer blocks that, blank the page so it
   can't be used as clickjacking bait. (No-frame loads — the normal case — do
   nothing.) The header version is also set in _headers for header-capable hosts. */
if (window.top !== window.self) {
    try {
        window.top.location = window.self.location;
    } catch (e) {
        document.documentElement.style.display = 'none';
    }
}

const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
const finePointer = window.matchMedia('(pointer: fine)');

/* -- chapter intro ------------------------------------------------------ */
/* First visit only. Returning within the session gets an instant page. */

function chapterIntro() {
    const curtain = document.querySelector('[data-chapter]');
    if (!curtain) return;

    const seen = sessionStorage.getItem('allure:seen') === '1';
    if (seen || reduced.matches) {
        curtain.remove();
        return;
    }

    document.body.style.overflow = 'hidden';
    const lift = () => {
        curtain.classList.add('is-lifted');
        document.body.style.overflow = '';
        sessionStorage.setItem('allure:seen', '1');
        curtain.addEventListener('transitionend', () => curtain.remove(), { once: true });
    };
    // Hold the frame long enough to read as a title card, never long enough to annoy.
    window.addEventListener('load', () => setTimeout(lift, 1500), { once: true });
}

/* -- scroll reveals ----------------------------------------------------- */

function reveals() {
    const targets = document.querySelectorAll('.reveal, .unmask');
    if (!targets.length) return;

    if (reduced.matches || !('IntersectionObserver' in window)) {
        targets.forEach((el) => el.classList.add('is-in'));
        return;
    }

    const io = new IntersectionObserver(
        (entries) => {
            entries.forEach((entry) => {
                if (!entry.isIntersecting) return;
                entry.target.classList.add('is-in');
                io.unobserve(entry.target);
            });
        },
        { threshold: 0.15, rootMargin: '0px 0px -8% 0px' }
    );

    targets.forEach((el) => io.observe(el));
}

/* -- hero headline unmask ----------------------------------------------- */
/* The hero must not wait for the observer — it plays as the curtain lifts. */

function heroReveal() {
    const hero = document.querySelector('[data-hero]');
    if (!hero) return;
    const delay = sessionStorage.getItem('allure:seen') === '1' ? 200 : 1400;
    setTimeout(() => hero.classList.add('is-in'), reduced.matches ? 0 : delay);
}

/* -- nav: emerges and recedes ------------------------------------------- */

function nav() {
    const bar = document.querySelector('[data-nav]');
    if (!bar) return;

    const toggle = bar.querySelector('[data-nav-toggle]');
    toggle?.addEventListener('click', () => {
        const open = bar.classList.toggle('is-open');
        toggle.setAttribute('aria-expanded', String(open));
        document.body.style.overflow = open ? 'hidden' : '';
    });

    // Close the mobile sheet on navigate, so the chapter cut isn't hidden behind it.
    bar.querySelectorAll('.nav__link').forEach((link) =>
        link.addEventListener('click', () => {
            bar.classList.remove('is-open');
            toggle?.setAttribute('aria-expanded', 'false');
            document.body.style.overflow = '';
        })
    );

    let last = window.scrollY;
    let ticking = false;

    const update = () => {
        const y = window.scrollY;
        bar.classList.toggle('is-stuck', y > 40);
        // Never hide the bar while the mobile sheet is open — it holds the close button.
        const hide = y > last && y > 400 && !bar.classList.contains('is-open');
        bar.classList.toggle('is-hidden', hide);
        last = y;
        ticking = false;
    };

    window.addEventListener(
        'scroll',
        () => {
            if (ticking) return;
            ticking = true;
            requestAnimationFrame(update);
        },
        { passive: true }
    );
}

/* -- ambient ember cursor ----------------------------------------------- */

function emberCursor() {
    if (reduced.matches || !finePointer.matches) return;

    const glow = document.querySelector('[data-ember]');
    if (!glow) return;

    let x = window.innerWidth / 2;
    let y = window.innerHeight / 2;
    let cx = x;
    let cy = y;
    let raf = 0;

    const frame = () => {
        // Trailing lerp — the light lags the pointer, which is what sells it as light.
        cx += (x - cx) * 0.08;
        cy += (y - cy) * 0.08;
        glow.style.setProperty('--cx', `${cx}px`);
        glow.style.setProperty('--cy', `${cy}px`);

        if (Math.abs(x - cx) > 0.4 || Math.abs(y - cy) > 0.4) {
            raf = requestAnimationFrame(frame);
        } else {
            raf = 0;
        }
    };

    window.addEventListener(
        'pointermove',
        (e) => {
            x = e.clientX;
            y = e.clientY;
            glow.classList.add('is-lit');
            if (!raf) raf = requestAnimationFrame(frame);
        },
        { passive: true }
    );

    document.addEventListener('pointerleave', () => glow.classList.remove('is-lit'));
}

/* -- magnetic CTA -------------------------------------------------------- */

function magnetic() {
    if (reduced.matches || !finePointer.matches) return;

    document.querySelectorAll('[data-magnetic]').forEach((el) => {
        const strength = Number(el.dataset.magnetic) || 0.35;

        el.addEventListener('pointermove', (e) => {
            const r = el.getBoundingClientRect();
            const dx = e.clientX - (r.left + r.width / 2);
            const dy = e.clientY - (r.top + r.height / 2);
            el.style.setProperty('--pull-x', `${dx * strength}px`);
            el.style.setProperty('--pull-y', `${dy * strength}px`);
        });

        const release = () => {
            el.style.setProperty('--pull-x', '0px');
            el.style.setProperty('--pull-y', '0px');
        };
        el.addEventListener('pointerleave', release);
        el.addEventListener('blur', release);
    });
}

/* -- work covers: pointer parallax + video on hover --------------------- */

function covers() {
    document.querySelectorAll('[data-cover]').forEach((cover) => {
        const media = cover.querySelector('[data-cover-media]');
        const video = cover.querySelector('video');

        if (media && !reduced.matches && finePointer.matches) {
            cover.addEventListener('pointermove', (e) => {
                const r = cover.getBoundingClientRect();
                const px = (e.clientX - r.left) / r.width - 0.5;
                const py = (e.clientY - r.top) / r.height - 0.5;
                media.style.setProperty('--px', `${px * -18}px`);
                media.style.setProperty('--py', `${py * -18}px`);
            });
            cover.addEventListener('pointerleave', () => {
                media.style.setProperty('--px', '0px');
                media.style.setProperty('--py', '0px');
            });
        }

        if (video) {
            cover.addEventListener('pointerenter', () => {
                // play() rejects if the pointer leaves before the video is ready.
                video.play().catch(() => {});
            });
            cover.addEventListener('pointerleave', () => {
                video.pause();
                video.currentTime = 0;
            });
        }
    });
}

/* -- blur-up images ------------------------------------------------------ */

function blurUp() {
    document.querySelectorAll('img[data-blur]').forEach((img) => {
        const done = () => img.classList.add('is-loaded');
        if (img.complete && img.naturalWidth) done();
        else img.addEventListener('load', done, { once: true });
    });
}

/* -- boot ---------------------------------------------------------------- */

chapterIntro();
heroReveal();
reveals();
nav();
emberCursor();
magnetic();
covers();
blurUp();
