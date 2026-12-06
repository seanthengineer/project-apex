import type { Metadata } from "next";
import styles from "../lab.module.css";
import car from "../car/car.module.css";
import { Car2026Lab } from "./Car2026Lab";

export const metadata: Metadata = { title: "2026 car feasibility" };

const BASELINE: { item: string; value: string; source: string }[] = [
  { item: "Wheelbase", value: "3,400 mm (the maximum)", source: "C2.3.3" },
  { item: "Width", value: "1,900 mm: nothing but tyres and rims beyond 950 mm from the centreline", source: "C2.3.1" },
  { item: "Wheels", value: "18 inch rims, lip diameter 496 mm", source: "C10.7.3" },
  { item: "Tyres", value: "705 x 280 mm front, 710 x 375 mm rear", source: "Tyre supplier (not sized in Section C)" },
  { item: "Nose height", value: "Top under an 11 m diameter cylinder; underside rising to 225 mm at the front axle", source: "App C2, 12.1 and 12.2" },
  { item: "Front wing", value: "Three profiles inside a swept envelope 1,350 mm wide; primary and secondary flaps move", source: "C3.10, App C2 21 to 23" },
  { item: "Rear wing", value: "Fixed main plane plus a flap of up to two elements turning about a Y-aligned axis; no beam wing", source: "C3.11, App C2 30 and 31" },
  { item: "Sidepods and engine cover", value: "Inlet envelope swept back from XF 900 to 1,200; cover narrowing to 300 mm half-width", source: "App C2 16 and 17" },
  { item: "Floor", value: "Flat floor stepping in ahead of the rear tyres, diffuser rising to Z 250", source: "App C2 4 and 10" },
  { item: "Wheel wake boards", value: "Vertical boards ahead of the sidepods", source: "App C2 7" },
  { item: "Active aero states", value: "Corner Mode and Straight Mode", source: "C3.10, C3.11" },
];

export default function Car2026Page() {
  return (
    <>
      <header className={styles.header}>
        <h1>2026 car feasibility study</h1>
        <p className={styles.lede}>
          An original, unbranded Formula 1 car of the 2026 generation, built in code inside the
          reference volumes of the FIA 2026 Technical Regulations (Section C, Issue 21, 19 October
          2026). No model, texture or livery comes from anywhere else.
        </p>
      </header>

      <section className={styles.section} aria-labelledby="scene-h">
        <h2 id="scene-h">Model</h2>
        <Car2026Lab />
        <p className={styles.note}>
          The regulations define legal volumes, not a car. The shapes inside them are original
          design choices, so this is a plausible 2026-era car rather than any team&apos;s car. The
          checks test the modelled volumes only; they do not establish that the design is legal.
          Straight Mode flattens the flap angles for illustration; the real flap kinematics are
          not modelled.
        </p>
      </section>

      <section className={styles.section} aria-labelledby="base-h">
        <h2 id="base-h">Regulation baseline</h2>
        <div className={car.tableWrap}>
          <table className={car.table}>
            <thead>
              <tr>
                <th scope="col">Item</th>
                <th scope="col">Value used</th>
                <th scope="col">Source</th>
              </tr>
            </thead>
            <tbody>
              {BASELINE.map((b) => (
                <tr key={b.item}>
                  <th scope="row">{b.item}</th>
                  <td>{b.value}</td>
                  <td>{b.source}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
