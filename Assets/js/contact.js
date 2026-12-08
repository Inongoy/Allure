/* =========================================================================
   ALLURE — Contact form (EmailJS, browser-side, no backend)

   ┌─ SETUP ──────────────────────────────────────────────────────────────┐
   │ 1. emailjs.com → create a service and an email template.             │
   │ 2. Paste the three IDs below. The public key is safe to commit —     │
   │    it is a publishable key, not a secret.                            │
   │ 3. Your EmailJS template should reference these variables:           │
   │      {{from_name}}  {{reply_to}}  {{company}}  {{message}}           │
   │                                                                      │
   │ Until these are filled in, the form stays usable: it falls back to   │
   │ opening the visitor's mail client with the message pre-filled, and   │
   │ says so plainly. It never silently drops an enquiry.                 │
   └──────────────────────────────────────────────────────────────────────┘

   SECURITY — client-side email has no backend to hide behind, so the controls live
   in the EmailJS dashboard, not here:
     • The public key is publishable, but LOCK IT DOWN: restrict it to this site's
       domain(s) and set a monthly quota / rate limit. Otherwise it can be scraped
       from this file and used to burn your quota with spam.
     • The honeypot below stops naive bots on THIS page — it does NOT stop calls made
       straight to the EmailJS API. Domain allow-listing + quota is the real defence.
     • Make the email TEMPLATE render {{message}} etc. as PLAIN TEXT (or escape HTML),
       so a sender cannot inject markup or links into the email you receive.
   ========================================================================= */

const EMAILJS = {
    publicKey: 'ut83ZsYNddEYeMjrX',
    serviceId: 'service_dw6xzzo',
    templateId: 'template_s8h4dzo',
};

const INBOX = 'AllureCreativeCollective@gmail.com';

const configured = !Object.values(EMAILJS).some((v) => v.startsWith('YOUR_'));

const form = document.querySelector('[data-contact-form]');
const button = form?.querySelector('[data-send]');
const status = form?.querySelector('[data-status]');
const label = button?.querySelector('[data-send-label]');

function say(message, kind = '') {
    if (!status) return;
    status.textContent = message;
    status.className = `ct-status is-shown ${kind}`;
}

/* Hand off to the visitor's mail client, so an unconfigured form still works. */
function mailtoFallback({ name, email, company, message }) {
    const body = [
        `Name: ${name}`,
        `Email: ${email}`,
        company ? `Company: ${company}` : null,
        '',
        message,
    ]
        .filter((line) => line !== null)
        .join('\n');

    window.location.href =
        `mailto:${INBOX}` +
        `?subject=${encodeURIComponent(`New project enquiry from ${name}`)}` +
        `&body=${encodeURIComponent(body)}`;

    say('Opening your mail app. Hit send and it reaches us.', 'is-sent');
}

async function send(payload) {
    // Self-hosted (Assets/js/vendor) and loaded in contact.html; guard in case it
    // failed to load.
    if (!window.emailjs) throw new Error('EmailJS SDK unavailable');

    return window.emailjs.send(EMAILJS.serviceId, EMAILJS.templateId, {
        from_name: payload.name,
        reply_to: payload.email,
        company: payload.company || 'n/a',
        message: payload.message,
    });
}

form?.addEventListener('submit', async (event) => {
    event.preventDefault();

    // Surface validation styling only now that they've actually tried to send.
    form.classList.add('is-validated');
    if (!form.reportValidity()) return;

    const data = new FormData(form);

    // Honeypot: a human never fills a field they cannot see.
    if (data.get('website')) {
        say('Thanks, message sent.', 'is-sent');
        form.reset();
        return;
    }

    const payload = {
        name: String(data.get('name') || '').trim(),
        email: String(data.get('email') || '').trim(),
        company: String(data.get('company') || '').trim(),
        message: String(data.get('message') || '').trim(),
    };

    if (!configured) {
        mailtoFallback(payload);
        return;
    }

    button?.classList.add('is-sending');
    button?.setAttribute('disabled', '');
    if (label) label.textContent = 'Sending';
    say('Sending…');

    try {
        await send(payload);

        button?.classList.remove('is-sending');
        button?.classList.add('is-sent');
        if (label) label.textContent = 'Sent';
        say("Got it. We read every one of these. Expect a reply within two days.", 'is-sent');
        form.classList.remove('is-validated');
        form.reset();

        // Let them send a second enquiry rather than stranding the button on "Sent".
        setTimeout(() => {
            button?.classList.remove('is-sent');
            button?.removeAttribute('disabled');
            if (label) label.textContent = 'Send it';
        }, 4000);
    } catch (error) {
        button?.classList.remove('is-sending');
        button?.removeAttribute('disabled');
        if (label) label.textContent = 'Send it';
        say(
            `That didn't send. Write to ${INBOX} directly and we'll pick it up there.`,
            'is-error'
        );
        console.error('[allure] contact send failed:', error);
    }
});

if (configured && window.emailjs) {
    window.emailjs.init({ publicKey: EMAILJS.publicKey });
}
