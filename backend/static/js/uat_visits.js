/* Log kunjungan UAT (hanya dimuat di mode UAT multi-salinan).
 * Mengirim klik tautan, bagian yang dibuka, tab, serta filter/pencarian.
 * Tidak mengirim isi ketikan apa pun kecuali kata kunci pencarian. */
(function () {
    "use strict";
    var script = document.currentScript;
    var url = script && script.getAttribute("data-url");
    if (!url || !navigator.sendBeacon) { return; }
    var SEARCH = /^(q|search|cari|keyword|kata_kunci|kata-kunci)$/i;

    function csrf() {
        var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
        return match ? match[1] : "";
    }
    function text(el) { return (el && el.textContent || "").replace(/\s+/g, " ").trim().slice(0, 120); }
    function send(data) {
        var form = new FormData();
        form.append("csrfmiddlewaretoken", csrf());
        form.append("halaman", window.location.pathname + window.location.search);
        Object.keys(data).forEach(function (key) { form.append(key, data[key]); });
        try { navigator.sendBeacon(url, form); } catch (e) { /* abaikan */ }
    }
    function inPostForm(el) {
        var form = el.form || el.closest("form");
        return form && (form.getAttribute("method") || "get").toLowerCase() === "post";
    }

    document.addEventListener("click", function (event) {
        var target = event.target;
        if (!target || !target.closest) { return; }
        var tab = target.closest('[data-bs-toggle="tab"], [data-bs-toggle="pill"]');
        if (tab) { send({ jenis: "tab", label: text(tab) }); return; }
        var link = target.closest("a[href]");
        if (!link) { return; }
        var external = link.host && link.host !== window.location.host;
        var label = text(link);
        if (external || /sumber/i.test(label)) {
            send({ jenis: external ? "klik_tautan_luar" : "klik_tautan", label: label, href: link.href.slice(0, 300) });
        }
    }, true);

    // <details> (mis. "Riwayat Sinyal") tidak bubble: tangkap di fase capture.
    document.addEventListener("toggle", function (event) {
        var details = event.target;
        if (details && details.tagName === "DETAILS" && details.open) {
            send({ jenis: "buka_bagian", label: text(details.querySelector("summary")) });
        }
    }, true);

    document.addEventListener("change", function (event) {
        var el = event.target;
        if (!el || !el.tagName) { return; }
        var name = el.name || el.id || "";
        if (el.tagName === "SELECT") {
            if (inPostForm(el)) { return; }
            var option = el.options[el.selectedIndex];
            send({ jenis: "filter", nama: name, nilai: option ? text(option) : el.value });
        } else if (el.type === "checkbox" || el.type === "radio") {
            if (inPostForm(el)) { return; }
            send({ jenis: "filter", nama: name, nilai: (el.checked ? "pilih:" : "lepas:") + el.value });
        } else if (el.type === "search" || SEARCH.test(name)) {
            send({ jenis: "cari", nama: name, nilai: (el.value || "").slice(0, 100) });
        }
    }, true);
})();
