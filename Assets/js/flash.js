/* =========================================================================
   ALLURE — the living flash sheet

   The pieces are already in the page, positioned by CSS at their true spots in
   the artwork (see flash.css). This file only ever ADDS life:

     1. scatter  — throw each piece off toward the nearest screen edge
     2. assemble — on scroll-in, fly them home, big pieces landing first
     3. live     — pointer parallax by depth; the idle float is pure CSS

   If this file never loads, the sheet is simply the finished artwork. That is
   the point: nothing here is load-bearing for the image being visible.
   ========================================================================= */

const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
const finePointer = window.matchMedia('(pointer: fine)');

const sheet = document.querySelector('[data-flash]');

if (sheet) {
    const slots = [...sheet.querySelectorAll('.fl-slot')];

    /* -- depth ------------------------------------------------------------ */
    /* Big pieces read as near, small ones as far. Near things must travel
       further under the pointer, or the parallax reads as a flat sheet
       wobbling rather than as layers with air between them. */
    const areas = slots.map((s) => Number(s.dataset.area) || 1);
    const maxArea = Math.max(...areas, 1);

    slots.forEach((slot, i) => {
        if (slot.hasAttribute('data-welded')) {
            // Welded pieces are cut through the script's swash. They must all
            // parallax by the SAME amount or the severed strokes shear apart —
            // so they move as one rigid sheet, and only the free pieces get depth.
            slot._depth = 1;
            return;
        }
        const rel = Math.sqrt(areas[i] / maxArea);   // sqrt: area -> linear scale
        slot._depth = 0.3 + rel * 1.4;
    });

    /* -- 1. scatter ------------------------------------------------------- */
    /* Done in JS, not CSS, on purpose: a no-JS visitor must never land on a
       sheet that has been thrown apart with nothing to put it back. */

    function scatter() {
        slots.forEach((slot) => {
            const inner = slot.querySelector('.fl-in');
            // Direction: outward from the sheet's centre, so pieces exit the
            // frame the short way and fly back in from where they belong.
            const cx = parseFloat(slot.style.getPropertyValue('--x')) + 5;
            const cy = parseFloat(slot.style.getPropertyValue('--y')) + 5;
            const dx = (cx - 50) / 50;
            const dy = (cy - 50) / 50;
            const mag = Math.hypot(dx, dy) || 1;

            const throwBy = 55 + Math.random() * 45;   // vw/vh out of frame
            inner.style.setProperty('--ax', `${(dx / mag) * throwBy}vw`);
            inner.style.setProperty('--ay', `${(dy / mag) * throwBy}vh`);
            inner.style.setProperty('--ar', `${(Math.random() - 0.5) * 90}deg`);
            inner.style.setProperty('--as', '0.55');
            inner.style.setProperty('--ao', '0');
        });
    }

    /* -- 2. assemble ------------------------------------------------------ */

    function assemble() {
        // Land the big pieces first — the wolf and the wordmark arrive, then the
        // small stuff settles in around them. Reverse order would look like litter.
        const order = [...slots].sort(
            (a, b) => (Number(b.dataset.area) || 0) - (Number(a.dataset.area) || 0)
        );

        order.forEach((slot, i) => {
            const inner = slot.querySelector('.fl-in');
            const delay = i * 45 + Math.random() * 90;
            setTimeout(() => {
                inner.style.setProperty('--ax', '0px');
                inner.style.setProperty('--ay', '0px');
                inner.style.setProperty('--ar', '0deg');
                inner.style.setProperty('--as', '1');
                inner.style.setProperty('--ao', '1');
            }, delay);
        });
    }

    /* -- 3. pointer parallax ---------------------------------------------- */

    function parallax() {
        if (reduced.matches || !finePointer.matches) return;

        let tx = 0;
        let ty = 0;
        let cx = 0;
        let cy = 0;
        let raf = 0;

        const frame = () => {
            cx += (tx - cx) * 0.08;
            cy += (ty - cy) * 0.08;

            slots.forEach((slot) => {
                const d = slot._depth;
                slot.style.setProperty('--px', `${cx * d}px`);
                slot.style.setProperty('--py', `${cy * d}px`);
            });

            if (Math.abs(tx - cx) > 0.1 || Math.abs(ty - cy) > 0.1) {
                raf = requestAnimationFrame(frame);
            } else {
                raf = 0;
            }
        };

        sheet.addEventListener('pointermove', (e) => {
            const r = sheet.getBoundingClientRect();
            tx = ((e.clientX - r.left) / r.width - 0.5) * -34;
            ty = ((e.clientY - r.top) / r.height - 0.5) * -34;
            if (!raf) raf = requestAnimationFrame(frame);
        }, { passive: true });

        sheet.addEventListener('pointerleave', () => {
            tx = 0;
            ty = 0;
            if (!raf) raf = requestAnimationFrame(frame);
        });
    }

    /* -- boot -------------------------------------------------------------- */

    if (reduced.matches || !('IntersectionObserver' in window)) {
        // Nothing to do: the sheet is already the finished artwork.
        parallax();
    } else {
        scatter();
        const io = new IntersectionObserver(
            (entries) => {
                entries.forEach((entry) => {
                    if (!entry.isIntersecting) return;
                    assemble();
                    io.disconnect();
                });
            },
            { threshold: 0.25 }
        );
        io.observe(sheet);
        parallax();

        // Safety net: if the observer never fires (odd layouts, zero-height
        // parents), the sheet must not stay scattered forever.
        setTimeout(() => {
            const stuck = slots[0]?.querySelector('.fl-in');
            if (stuck && stuck.style.getPropertyValue('--ao') === '0') assemble();
        }, 6000);
    }
}
