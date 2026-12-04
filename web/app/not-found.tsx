import Link from "next/link";
import styles from "./not-found.module.css";

export default function NotFound() {
  return (
    <div className={styles.page}>
      <p className={styles.code}>404</p>
      <h1 className={styles.title}>Nothing at this address</h1>
      <p className={styles.body}>
        The page or research chapter you asked for does not exist. Chapters run
        from M01 to M10, with M08A alongside M08.
      </p>
      <ul className={styles.links}>
        <li>
          <Link href="/">Home</Link>
        </li>
        <li>
          <Link href="/trackside">Trackside</Link>
        </li>
        <li>
          <Link href="/research">Research Lab</Link>
        </li>
      </ul>
    </div>
  );
}
