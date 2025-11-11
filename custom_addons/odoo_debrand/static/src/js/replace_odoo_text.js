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
}

function replaceAttributes(element) {
    // Disable href attributes containing odoo
    const href = element.getAttribute('href');
    if (href && href.toLowerCase().includes('odoo')) {
        element.setAttribute('href', '#');
    }
    // Disable src attributes containing odoo
    const src = element.getAttribute('src');
    if (src && src.toLowerCase().includes('odoo')) {
        element.setAttribute('src', '');
    }
}    function scrubDocument(root) {
        // Process the current DOM snapshot for pending replacements.
        if (!root) {
            return;
        }
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
        let current = walker.nextNode();
        while (current) {
            if (current.nodeType === Node.TEXT_NODE) {
                replaceText(current);
            } else if (current.nodeType === Node.ELEMENT_NODE) {
                replaceAttributes(current);
            }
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
                if (mutation.type === 'attributes') {
                    replaceAttributes(mutation.target);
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
            attributes: true,
            attributeFilter: ['href', 'src'],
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
