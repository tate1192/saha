import { expect, test } from "@odoo/hoot";

import {
    groupStopsByCoordinate,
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

test("groupStopsByCoordinate stacks the jobs of one address", () => {
    const stops = [
        { seq: 1, located: true, lat: 40.98, lon: 29.03 },
        { seq: 2, located: true, lat: 40.98, lon: 29.12 },
        { seq: 3, located: true, lat: 40.98, lon: 29.12 },
        { seq: 4, located: false, lat: false, lon: false },
        { seq: 5, located: true, lat: 40.98, lon: 29.12 },
        { seq: 6, located: true, lat: 40.97, lon: 29.1 },
    ];
    const groups = groupStopsByCoordinate(stops);
    expect(groups.map((group) => group.map((stop) => stop.seq))).toEqual([
        [1],
        [2, 3, 5],
        [6],
    ]);
    expect(groupStopsByCoordinate([])).toEqual([]);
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
