const fs = require('node:fs');
const path = require('node:path');

/**
 * @type {import('next').NextConfig}
 */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  typescript: {
    ignoreBuildErrors: true,
  },
  // The UI lints with Biome (`pnpm run lint`), and ESLint is not installed. Next looks for
  // an ESLint config up through parent directories, so without this a stray .eslintrc*
  // above the build workspace would fail the build with "ESLint must be installed".
  eslint: {
    ignoreDuringBuilds: true,
  },
  productionBrowserSourceMaps: true,
};

// Turbopack compiles only files inside its root directory, which defaults to the
// directory of the nearest lockfile: this one. The runtime build workspace links
// node_modules to the dependencies installed with the package, outside the workspace
// (hyperglass/frontend/__init__.py), and the build then fails with "Could not find the
// Next.js package". In that case the root is the closest directory that holds both.
function turbopackRoot() {
  let modules;
  try {
    modules = fs.realpathSync(path.join(__dirname, 'node_modules'));
  } catch {
    return __dirname;
  }
  let root = __dirname;
  while (path.relative(root, modules).startsWith('..')) {
    root = path.dirname(root);
  }
  return root;
}

const root = turbopackRoot();
if (root !== __dirname) {
  nextConfig.turbopack = { root };
}

if (process.env.NODE_ENV === 'production') {
  nextConfig.output = 'export';
}

if (process.env.NODE_ENV === 'development') {
  nextConfig.rewrites = async () => [
    { source: '/api/query', destination: `${process.env.HYPERGLASS_URL}api/query` },
    // Shared results (`/?share=<id>`) are read from the backend's share API, and a
    // result's Share button creates (`POST /api/share`) and deletes them.
    { source: '/api/share', destination: `${process.env.HYPERGLASS_URL}api/share` },
    { source: '/api/share/:id', destination: `${process.env.HYPERGLASS_URL}api/share/:id` },
    { source: '/images/:image*', destination: `${process.env.HYPERGLASS_URL}images/:image*` },
  ];
}

module.exports = nextConfig;
