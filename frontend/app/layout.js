import '@fontsource-variable/geist';
import '@fontsource-variable/geist-mono';
import './styles.css';

export const metadata = {
  title: 'Risk Pilot | Investigation workspace',
  description: 'Investigate movements in synthetic USD bond risk and P&L.',
};

export default function Layout({ children }) {
  return <html lang="en"><body>{children}</body></html>;
}
