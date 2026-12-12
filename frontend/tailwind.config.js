export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: { extend: { colors: {
    navy: { 950: '#060d0c', 900: '#0b1716' },   // deep teal-black surfaces
    electric: '#19c37d',                         // primary accent (emerald)
  }, fontFamily: { sans: ['Inter', 'ui-sans-serif', 'system-ui', 'Segoe UI', 'sans-serif'] } } },
  plugins: [],
}
