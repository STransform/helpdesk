(function () {
    "use strict";

    if (window.odoo_debrand_replace_text_loaded) {
        return;
    }
    window.odoo_debrand_replace_text_loaded = true;

    // Keep all on-screen mentions aligned with the rebranding requirements.
    const TARGET = /odoo/ig;
    const SKIP_TAGS = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEXTAREA', 'CODE', 'PRE']);

function getReplacement(match, offset, string) {
    const before = string.substring(0, offset);
    let replacement;
    if (before === '' || /[.!?]\s*$/.test(before)) {
        replacement = 'System';
    } else {
        replacement = 'the system';
    }
    return replacement;
}

function replaceText(node) {
    const parent = node.parentNode;
    if (!parent || SKIP_TAGS.has(parent.nodeName)) {
        return;
    }
    const value = node.nodeValue;
    if (!value || value.toLowerCase().indexOf('odoo') === -1) {
        return;
    }
    node.nodeValue = value.replace(TARGET, getReplacement);
}    function scrubDocument(root) {
        // Process the current DOM snapshot for pending replacements.
        if (!root) {
            return;
        }
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
        let current = walker.nextNode();
        while (current) {
            replaceText(current);
            current = walker.nextNode();
        }
    }

    function setupObserver() {
        // Ensure new UI fragments are scrubbed as they appear.
        const observer = new MutationObserver((mutations) => {
            for (const mutation of mutations) {
                if (mutation.type === 'characterData') {
                    replaceText(mutation.target);
                }
                if (mutation.type === 'childList') {
                    mutation.addedNodes.forEach((node) => {
                        if (node.nodeType === Node.TEXT_NODE) {
                            replaceText(node);
                        } else if (node.nodeType === Node.ELEMENT_NODE) {
                            scrubDocument(node);
                        }
                    });
                }
            }
        });
        observer.observe(document.body, {
            characterData: true,
            childList: true,
            subtree: true,
        });
    }

    function boot() {
        scrubDocument(document.body);
        setupObserver();
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', boot);
    } else {
        boot();
    }

})();
