/** @type {import('next').NextConfig} */
const nextConfig = {
  // Fully static export: the site is a dataset browser, so it needs no server.
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  reactStrictMode: true,
};

export default nextConfig;
