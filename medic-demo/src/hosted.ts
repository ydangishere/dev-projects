/** True in the online demo on GitHub Pages: static files only, so there is no local model and no server-side routing. */
export const HOSTED = import.meta.env?.MODE === 'pages';
