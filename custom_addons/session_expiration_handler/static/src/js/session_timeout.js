/** @odoo-module **/

function fetchSessionTimeout() {
    return fetch('/web/session/session_timeout_info', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({}),
    })
        .then(res => res.json())
        .then(data => {
            const timeoutInMinutes = data.result?.session_timeout || 30;
            const userLang = data.result?.user_lang;
            const defaultLang = data.result?.default_lang;
            const redirectPage = data.result?.redirect_page;
            return {
                timeoutInMinutes,
                userLang,
                defaultLang,
                redirectPage,
            };
        })
        .catch(() => {
            return {
                timeoutInMinutes: 30,
                userLang: "en_EN",
                defaultLang: "en_EN",
                redirectPage: "message",
            };
        });
}

fetchSessionTimeout().then(({ timeoutInMinutes, userLang, defaultLang, redirectPage }) => {
    const timeout = timeoutInMinutes * 60 * 1000; // convert minutes to milliseconds
    let lastActivity = Date.now();

    const langCode = (userLang || defaultLang || 'en_US').split('_')[0];

    ['click', 'mousemove', 'keydown', 'scroll'].forEach(event => {
        document.addEventListener(event, () => {
            lastActivity = Date.now();
        });
    });

    setInterval(() => {
        const now = Date.now();
        const idleTime = now - lastActivity;

        if (idleTime >= timeout) {
            window.location.href = redirectPage === 'message'
                ? `/web/session/logout?redirect=/${langCode}/session/expired`
                : `/web/session/logout`;
        }
    }, 10000); // check every 10 seconds
});
