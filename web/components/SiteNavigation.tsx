'use client';
import {usePathname} from 'next/navigation';
const items=[{href:'/',label:'Matchups',icon:'M3 4h18v16H3z M3 9h18 M9 9v11'},{href:'/props',label:'Props',icon:'M6 20V10 M12 20V4 M18 20v-7'},{href:'/games',label:'Scores',icon:'M4 5h16v14H4z M8 9v6 M16 9v6 M11 12h2'},{href:'/results',label:'Results',icon:'M4 19h16 M6 15l4-4 4 2 5-8'}];
export default function SiteNavigation(){const path=usePathname();return <>
 <nav className="desktop-nav" aria-label="Main navigation">{items.map(item=><a key={item.href} href={item.href} aria-current={(item.href==='/'?path==='/':path.startsWith(item.href))?'page':undefined}>{item.label}</a>)}<a href="/about">About</a></nav>
 <nav className="mobile-nav" aria-label="Mobile navigation">{items.map(item=><a key={item.href} href={item.href} aria-current={(item.href==='/'?path==='/':path.startsWith(item.href))?'page':undefined}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={item.icon}/></svg><span>{item.label}</span></a>)}</nav>
 </>}
