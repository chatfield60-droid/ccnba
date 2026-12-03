import './globals.css';
import type {Metadata,Viewport} from 'next';
import SiteNavigation from '../components/SiteNavigation';
export const metadata:Metadata={title:'CC Analytics | NBA',description:'NBA matchups, player projections, book prices and graded model picks.'};
export const viewport:Viewport={width:'device-width',initialScale:1,themeColor:'#11243a'};
export default function Layout({children}:{children:React.ReactNode}){return <html lang="en"><body>
 <a className="skip-link" href="#main-content">Skip to content</a>
 <header className="site-header"><div className="wrap top"><a className="brand" href="/" aria-label="CC Analytics NBA home"><span className="brandmark">CC</span><span className="brandwords"><strong>CC Analytics</strong><small>NBA</small></span></a><span className="header-tag">The basketball board</span><SiteNavigation/></div></header>
 <main className="wrap" id="main-content">{children}</main><footer className="wrap"><span>CC Analytics NBA</span><a href="/about">About the model</a><span>@TheBestWager</span></footer>
 </body></html>}
