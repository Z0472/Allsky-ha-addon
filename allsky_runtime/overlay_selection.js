(() => {
    "use strict";
    const slots = ["daytimeoverlay", "nighttimeoverlay"];
    const $ = id => document.getElementById(id);
    const status = text => { $("selection-status").textContent = text; };
    let review = null, token = null, busy = false;
    function selected() {
        return slots.filter(slot => $("slot-" + slot).checked);
    }
    function controls() {
        const chosen = selected();
        const targets = chosen.map(slot => review?.targets[slot]);
        $("selection-stage").disabled = busy || !review || !chosen.length ||
            targets.some(target => !target || target !== targets[0]);
        $("selection-refresh").disabled = busy;
        $("selection-provision").disabled = busy || review?.canProvision !== true;
    }
    function clear() {
        review = token = null;
        $("selection-slots").disabled = true;
        for (const slot of slots) {
            $("slot-" + slot).checked = false;
            $("slot-" + slot).disabled = true;
            $("target-" + slot).textContent = "";
        }
    }
    async function refresh() {
        if (busy) return;
        busy = true; clear(); controls(); status("Loading selection...");
        try {
            const response = await fetch("./overlay_selection_api.php", {cache:"no-store", credentials:"same-origin", redirect:"error"});
            if (response.status === 409) {
                status("No eligible unchanged generic user template, or a configuration change is already pending.");
                return;
            }
            if (!response.ok) throw new Error("Review unavailable");
            const data = await response.json();
            const r = data.review;
            const hash = value => typeof value === "string" && /^[a-f0-9]{64}$/.test(value);
            if (!hash(data.token) || !hash(r?.base) || !hash(r?.template) ||
                typeof r.canProvision !== 'boolean' || !r.targets || slots.some(slot => ![null,"overlay-ZWO.json","overlay-ha-ZWO.json"].includes(r.targets[slot]))) {
                throw new Error("Invalid review");
            }
            review = r; token = data.token;
            $("selection-slots").disabled = false;
            for (const slot of slots) {
                const target = r.targets[slot];
                $("slot-" + slot).disabled = !target;
                $("target-" + slot).textContent = target ? "→ " + target : "(unsupported)";
            }
            status(r.canProvision ? "Create an inactive copy first. Active settings will remain unchanged." : "Select one or both slots with the same target. Nothing is selected automatically.");
        } catch (_) { clear(); status("Selection review unavailable."); }
        finally { busy = false; controls(); }
    }
    async function stage() {
        if ($("selection-stage").disabled || busy || !review) return;
        const chosen = selected();
        const payload = {base:review.base,template:review.template,slots:chosen,target:review.targets[chosen[0]]};
        busy = true; controls(); $("selection-slots").disabled = true;
        try {
            const response = await fetch("./overlay_selection_api.php", {
                method:"POST", credentials:"same-origin", redirect:"error", cache:"no-store",
                headers:{"Content-Type":"application/json","X-Allsky-CSRF":token},
                body:JSON.stringify(payload)
            });
            if (response.status !== 202) throw new Error("Stage rejected");
            const result = await response.json();
            if (result.status !== "staged" || typeof result.request !== "string" || !/^[a-f0-9]{64}$/.test(result.request)) throw new Error("Unconfirmed stage");
            status("Change staged. Restart the add-on manually to apply it.");
        } catch (_) { status("Change not confirmed. Refresh review before retrying; do not assume it was applied."); }
        finally { clear(); busy = false; controls(); }
    }
    async function provision() {
        if (busy || !review?.canProvision) return;
        busy = true; controls();
        const payload = {action:"provision",base:review.base,template:review.template};
        let success = false;
        try {
            const response = await fetch("./overlay_selection_api.php", {
                method:"POST",credentials:"same-origin",redirect:"error",cache:"no-store",
                headers:{"Content-Type":"application/json","X-Allsky-CSRF":token},body:JSON.stringify(payload)
            });
            if (response.status !== 201) throw new Error("Provision rejected");
            const result = await response.json();
            if (result.status !== "provisioned" || result.name !== "overlay-ha-ZWO.json" ||
                result.template !== payload.template) throw new Error("Provision not confirmed");
            success = true;
        } catch (_) { status("Creation not confirmed. Refresh review before retrying."); }
        finally { clear(); busy = false; controls(); }
        if (success) await refresh();
    }
    $("selection-provision").addEventListener("click", provision);
    for (const slot of slots) $("slot-" + slot).addEventListener("change", controls);
    $("selection-refresh").addEventListener("click", refresh);
    $("selection-stage").addEventListener("click", stage);
    refresh();
})();
