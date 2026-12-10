import type { Metadata } from "next";

import { Workstation } from "@/components/trackside/Workstation";

import styles from "./trackside.module.css";

export const metadata: Metadata = {
  title: "Trackside",
  description:
    "Two-lap qualifying comparison on a shared circuit reference: speed, throttle, brake status and gear.",
};

export default function TracksidePage() {
  return (
    <div className={styles.page}>
      <Workstation />
    </div>
  );
}
