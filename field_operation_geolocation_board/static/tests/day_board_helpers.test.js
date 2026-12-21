import { expect, test } from "@odoo/hoot";

import {
    searchKey,
    teamCanFrame,
    teamHasWork,
} from "../src/js/day_board_helpers";

test("searchKey folds Turkish letters both ways", () => {
    expect(searchKey("İlknur")).toBe("ilknur");
    expect(searchKey("ilknur")).toBe("ilknur");
    expect(searchKey("İclal Çinar")).toBe("iclal cinar");
    expect(searchKey("Yağlı Kanal")).toBe("yagli kanal");
    expect(searchKey("IŞIL")).toBe("isil");
    expect(searchKey("Tekin Bağış")).toBe("tekin bagis");
    expect(searchKey(undefined)).toBe("");
});

test("teamHasWork accepts a stop of the day or a live team", () => {
    expect(teamHasWork({ has_work: true })).toBe(true);
    expect(teamHasWork({ has_work: false, live: { lat: 1, lon: 2 } })).toBe(true);
    expect(teamHasWork({ has_work: false, live: false })).toBe(false);
    expect(teamHasWork(undefined)).toBe(false);
});

test("teamCanFrame needs a route or a visible live dot", () => {
    expect(teamCanFrame({ geometry: [[1, 2]] }, false)).toBe(true);
    expect(teamCanFrame({ geometry: [] }, false)).toBe(false);
    expect(teamCanFrame({ geometry: [], live: { lat: 1, lon: 2 } }, false)).toBe(
        false
    );
    expect(teamCanFrame({ geometry: [], live: { lat: 1, lon: 2 } }, true)).toBe(
        true
    );
    expect(teamCanFrame({ geometry: [], live: false }, true)).toBe(false);
    expect(teamCanFrame(undefined, true)).toBe(false);
});
