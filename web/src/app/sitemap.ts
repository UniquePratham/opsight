import type { MetadataRoute } from "next";
import { dataset } from "@/data";

const BASE = "https://opsight-benchmark.vercel.app";

/**
 * A static sitemap for the public routes.
 *
 * Task pages are included because they are the substance of the benchmark; test-split
 * pages are listed too, since the page itself withholds the reference and only the input
 * is public.
 */
export const dynamic = "force-static";

export default function sitemap(): MetadataRoute.Sitemap {
  const routes = ["", "/studio/", "/tasks/", "/scenarios/", "/evaluation/", "/validation/", "/reports/", "/review/"];
  const pages: MetadataRoute.Sitemap = routes.map((route) => ({
    url: `${BASE}${route}`,
    changeFrequency: route === "" ? "weekly" : "monthly",
    priority: route === "" ? 1 : 0.7,
  }));
  const tasks: MetadataRoute.Sitemap = dataset.tasks.map((task) => ({
    url: `${BASE}/tasks/${task.taskId}/`,
    changeFrequency: "yearly",
    priority: 0.4,
  }));
  return [...pages, ...tasks];
}
