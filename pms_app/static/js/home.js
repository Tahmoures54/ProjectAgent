(function () {
    "use strict";

    var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    var counters = document.querySelectorAll("[data-counter]");
    if (counters.length && "IntersectionObserver" in window) {
        var counterObserver = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (!entry.isIntersecting) return;
                var el = entry.target;
                var target = parseFloat(el.dataset.target);
                var decimals = parseInt(el.dataset.decimals || "0", 10);
                var span = el.querySelector(".counter");
                if (!span || Number.isNaN(target)) {
                    counterObserver.unobserve(el);
                    return;
                }
                var toFa = function (n) {
                    return n.toLocaleString("fa-IR", {
                        minimumFractionDigits: decimals,
                        maximumFractionDigits: decimals,
                    });
                };
                if (reduceMotion) {
                    span.textContent = toFa(target);
                    counterObserver.unobserve(el);
                    return;
                }
                var duration = 1400;
                var start = performance.now();
                var tick = function (now) {
                    var p = Math.min((now - start) / duration, 1);
                    var eased = 1 - Math.pow(1 - p, 3);
                    span.textContent = toFa(target * eased);
                    if (p < 1) requestAnimationFrame(tick);
                    else span.textContent = toFa(target);
                };
                requestAnimationFrame(tick);
                counterObserver.unobserve(el);
            });
        }, { threshold: 0.4 });
        counters.forEach(function (c) {
            counterObserver.observe(c);
        });
    }

    var stage = document.querySelector("[data-banner-stage]");
    var pile = document.querySelector("[data-banner-pile]");
    var banners = pile ? pile.querySelectorAll("[data-banner]") : [];

    var expandPile = function () {
        if (!pile) return;
        pile.classList.add("is-expanded");
        banners.forEach(function (banner) {
            banner.classList.add("is-dealt");
        });
    };

    var playBanners = function () {
        if (!pile || pile.dataset.played === "1") return;
        pile.dataset.played = "1";
        if (reduceMotion) {
            expandPile();
            return;
        }
        banners.forEach(function (banner, i) {
            window.setTimeout(function () {
                banners.forEach(function (other) {
                    other.classList.remove("is-front");
                });
                banner.classList.add("is-dealt", "is-front");
            }, i * 320);
        });
        window.setTimeout(expandPile, banners.length * 320 + 800);
    };

    if (pile && banners.length) {
        if (reduceMotion) {
            expandPile();
        } else if ("IntersectionObserver" in window) {
            var bannerObserver = new IntersectionObserver(function (entries) {
                entries.forEach(function (entry) {
                    if (!entry.isIntersecting) return;
                    playBanners();
                    bannerObserver.disconnect();
                });
            }, { threshold: 0.25 });
            bannerObserver.observe(stage || pile);
        } else {
            expandPile();
        }
    }

    var tabs = document.querySelectorAll(".showcase__tab");
    var panels = document.querySelectorAll(".showcase__panel");
    var activateTab = function (tab, moveFocus) {
        var target = tab.dataset.target;
        tabs.forEach(function (t) {
            var on = t === tab;
            t.classList.toggle("is-active", on);
            t.setAttribute("aria-selected", on ? "true" : "false");
            t.tabIndex = on ? 0 : -1;
        });
        panels.forEach(function (panel) {
            panel.classList.toggle("is-active", panel.id === target);
        });
        if (moveFocus) tab.focus();
    };

    tabs.forEach(function (tab, index) {
        tab.addEventListener("click", function () {
            activateTab(tab, false);
        });
        tab.addEventListener("keydown", function (event) {
            var next = index;
            if (event.key === "ArrowRight" || event.key === "ArrowDown") {
                next = (index + 1) % tabs.length;
            } else if (event.key === "ArrowLeft" || event.key === "ArrowUp") {
                next = (index - 1 + tabs.length) % tabs.length;
            } else if (event.key === "Home") {
                next = 0;
            } else if (event.key === "End") {
                next = tabs.length - 1;
            } else {
                return;
            }
            event.preventDefault();
            activateTab(tabs[next], true);
        });
    });

    document.querySelectorAll('a[href^="#"]').forEach(function (a) {
        a.addEventListener("click", function (e) {
            var href = a.getAttribute("href");
            if (!href || href.length < 2) return;
            var target = document.querySelector(href);
            if (target) {
                e.preventDefault();
                target.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "start" });
            }
        });
    });

    document.querySelectorAll(".faq-item").forEach(function (item) {
        item.addEventListener("toggle", function () {
            if (!item.open) return;
            document.querySelectorAll(".faq-item").forEach(function (other) {
                if (other !== item) other.open = false;
            });
        });
    });
})();
