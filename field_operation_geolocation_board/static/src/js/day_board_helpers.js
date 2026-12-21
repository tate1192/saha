/** @odoo-module **/

import { _t } from "@web/core/l10n/translation";

/**
 * Small helpers shared by the board components.
 */

const ESCAPE_MAP = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
};

/** Escape a value before putting it in a Leaflet popup (HTML string). */
export function escapeHtml(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ESCAPE_MAP[char]);
}

/** "12,4 km" with the dot decimal separator Odoo uses for this locale. */
export function formatKm(value) {
    const number = Number(value || 0);
    return `${number.toFixed(1)} km`;
}

/**
 * A locale-proof search key: "İlknur" and "ilknur" (or "ICLAL" and "İclal")
 * must find each other. ``toLocaleLowerCase`` alone turns "İ" into "i" plus a
 * combining dot, so a dispatcher typing plain Turkish never matched the names.
 */
export function searchKey(value) {
    return String(value || "")
        .replace(/İ/g, "i")
        .replace(/I/g, "i")
        .toLowerCase()
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/ı/g, "i");
}

/** A team has work when it has a stop of the day or a live position. */
export function teamHasWork(team) {
    return Boolean(team && (team.has_work || team.live));
}

/** Whether the map has anything to frame for this team (route or live dot). */
export function teamCanFrame(team, showLive) {
    if (!team) {
        return false;
    }
    if (team.geometry && team.geometry.length) {
        return true;
    }
    return Boolean(
        showLive &&
            team.live &&
            team.live.lat !== false &&
            team.live.lon !== false
    );
}

/**
 * Group the located stops that share one coordinate (same address, several
 * jobs). The order of the first appearance is kept; unlocated stops are left
 * out because there is nothing to pin.
 */
export function groupStopsByCoordinate(stops) {
    const groups = new Map();
    for (const stop of stops) {
        if (!stop.located) {
            continue;
        }
        const key = `${Number(stop.lat).toFixed(5)},${Number(stop.lon).toFixed(5)}`;
        if (!groups.has(key)) {
            groups.set(key, []);
        }
        groups.get(key).push(stop);
    }
    return [...groups.values()];
}

/** A short "2 min ago" label for the last known GPS position. */
export function relativeTime(minutes) {
    if (minutes === false || minutes === undefined || minutes === null) {
        return "";
    }
    if (minutes < 1) {
        return _t("just now");
    }
    if (minutes < 60) {
        return minutes === 1 ? _t("1 min ago") : `${minutes} ${_t("min ago")}`;
    }
    const hours = Math.floor(minutes / 60);
    if (hours < 24) {
        return hours === 1 ? _t("1 hour ago") : `${hours} ${_t("hours ago")}`;
    }
    const days = Math.floor(hours / 24);
    return days === 1 ? _t("1 day ago") : `${days} ${_t("days ago")}`;
}
