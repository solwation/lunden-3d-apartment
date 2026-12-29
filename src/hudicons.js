import { TOUCH } from './config.js';
// Own 24 px outline drawings: one stroke, no emoji/font dependency or icon library (#525).
const paths={
 sofa:'<path d="M5 11V7a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v4M5 17v2m14-2v2M5 12h14M4 10a2 2 0 0 0-2 2v5h20v-5a2 2 0 0 0-4 0v3H6v-3a2 2 0 0 0-2-2Z"/>',
 ruler:'<path d="m4 16 12-12 4 4L8 20Zm3-3 2 2m1-5 2 2m1-5 2 2"/>',
 crouch:'<circle cx="13" cy="4" r="2"/><path d="m11 8-3 4 6 3-5 6m2-13 4 3 4 1m-5 3 4 4h4"/>',
 stats:'<path d="M3 3v18h18M7 17v-5m5 5V6m5 11v-8"/>',
 power:'<path d="M12 2v9m-5-7a9 9 0 1 0 10 0"/>',
 rotate:'<path d="M20 8a8 8 0 1 0 0 8m0-13v5h-5"/>',
 up:'<path d="m5 10 7-7 7 7M12 3v18"/>',jump:'<path d="M4 21h16M12 17V4m-5 5 5-5 5 5"/>',down:'<path d="m5 14 7 7 7-7M12 3v18"/>',
 left:'<path d="m15 5-7 7 7 7"/>',right:'<path d="m9 5 7 7-7 7"/>',
 pause:'<path d="M8 5v14m8-14v14"/>',play:'<path d="m8 4 12 8-12 8Z"/>',
 volume:'<path d="M11 4 5 9H2v6h3l6 5Zm4 4a6 6 0 0 1 0 8m3-11a10 10 0 0 1 0 14"/>',
 'volume-off':'<path d="M11 4 5 9H2v6h3l6 5Zm5 5 6 6m0-6-6 6"/>',
 'volume-down':'<path d="M11 4 5 9H2v6h3l6 5Zm5 8h6"/>',
 'volume-up':'<path d="M11 4 5 9H2v6h3l6 5Zm5 8h6m-3-3v6"/>',
 terminal:'<path d="m4 5 7 7-7 7m9 0h7"/>',
 chat:'<path d="M4 5h16v11H10l-5 4v-4H4Z"/>','chat-off':'<path d="M4 5h16v11H10l-5 4v-4H4ZM3 3l18 18"/>', // the chat column on / hidden (#675)
 close:'<path d="m6 6 12 12M18 6 6 18"/>',
 previous:'<path d="M4 5v14m15-14-11 7 11 7Z"/>',next:'<path d="M20 5v14M5 5l11 7-11 7Z"/>',
 rewind:'<path d="m11 5-8 7 8 7Zm10 0-8 7 8 7Z"/>',forward:'<path d="m3 5 8 7-8 7Zm10 0 8 7-8 7Z"/>',
 pin:'<path d="m9 3 10 3-4 5v5l-8-3 3-4Zm2 12-5 7"/>',
 trash:'<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7"/>',
 cheers:'<path d="M6 3h5l-.5 6a2.5 2.5 0 0 1-4 0zM8.5 11.5V19M6 19h5M13 3h5l-.5 6a2.5 2.5 0 0 1-4 0zM15.5 11.5V19M13 19h5"/>',
 football:'<circle cx="12" cy="12" r="9"/><path d="m12 7 4 3-1.5 5h-5L8 10Zm0 0V3m4 7 4-2m-5.5 7 3 4m-8-4-3 4M8 10 4 8"/>',
 basketball:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3v18M5.6 5.6c6 1 6 11.8 0 12.8m12.8-12.8c-6 1-6 11.8 0 12.8"/>',
 spray:'<path d="M8 9h7v12H8zM9 9V6h5v3M11 6V4h2M17 5l2-1m-2 4h3m-3 3 2 1"/>',
 binoculars:'<circle cx="7" cy="15" r="4"/><circle cx="17" cy="15" r="4"/><path d="M10 14h4M4 12l2-8h3l1 4m10 4-2-8h-3l-1 4"/>',
 bell:'<path d="M6 17V11a6 6 0 0 1 12 0v6l2 2H4Zm4 4h4"/>',
 rocket:'<path d="M8 16c0-8 4-12 8-13 1 4 0 10-5 14Zm0-7-4 2-1 6 5-2m7-1 1 4-5 3-1-4m-4 2-3 3"/><circle cx="12" cy="8" r="1.5"/>',
 web:'<path d="M12 3v18M3 12h18M5.6 5.6l12.8 12.8m0-12.8L5.6 18.4"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="8.5"/>',
 vacuum:'<path d="M5 20h10v-5H5Zm5-5V7a4 4 0 0 1 8 0v7m0-4h3v10m-2 0h4"/>',
 // weather (#660): 'sun' | 'moon' | 'cloud' | 'rain' | 'snow' | 'hail' | 'storm', the same kinds as Nests.weatherNow()
 sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5"/>',
 moon:'<path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5Z"/>',
 cloud:'<path d="M7 18a4.5 4.5 0 0 1-.6-8.96A6 6 0 0 1 18 10.5 3.8 3.8 0 0 1 17.5 18Z"/>',
 rain:'<path d="M7 14a4.5 4.5 0 0 1-.6-8.96A6 6 0 0 1 18 6.5 3.8 3.8 0 0 1 17.5 14ZM8 17l-1 3m5-3-1 3m5-3-1 3"/>',
 snow:'<path d="M7 14a4.5 4.5 0 0 1-.6-8.96A6 6 0 0 1 18 6.5 3.8 3.8 0 0 1 17.5 14ZM8 18v.01M12 20v.01m4-2v.01"/>',
 hail:'<path d="M7 14a4.5 4.5 0 0 1-.6-8.96A6 6 0 0 1 18 6.5 3.8 3.8 0 0 1 17.5 14Z"/><circle cx="8" cy="18" r="1"/><circle cx="12" cy="20" r="1"/><circle cx="16" cy="18" r="1"/>',
 storm:'<path d="M7 14a4.5 4.5 0 0 1-.6-8.96A6 6 0 0 1 18 6.5 3.8 3.8 0 0 1 17.5 14ZM12.5 12l-3 4.5h4l-2 4.5"/>',
};
/** The weather symbol in the HUD badge (#660): an outline icon, no emoji. `el` keeps the kind in data-kind. */
export function setWeatherIcon(el,kind,label) {
 if(!el||el.dataset.kind===kind)return;
 el.innerHTML=`<svg class="hud-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${paths[kind]}</svg>`;
 el.dataset.kind=kind;el.title=label;el.setAttribute('aria-label',label);
}
/** The outdoor temperature for the HUD badge (#674): "12°", "−3°" (a real minus sign), "" while there is none. */
export function formatTemp(t) {
 if(t==null||!Number.isFinite(t))return '';
 const v=Math.round(t);
 return `${v<0?'\u2212':''}${Math.abs(v)}\u00b0`;
}
const iconSvg=name=>`<svg class="hud-icon" viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${paths[name]}</svg>`;
export function setIcon(button,name,label) {
 if(!button)return;
 if(button.dataset.hudIcon!==name||!button.querySelector('.hud-icon')){
   button.innerHTML=iconSvg(name);
   button.dataset.hudIcon=name;
 }
 button.classList.add('hud-button','hud-icon-button');
 if(label&&button.getAttribute('aria-label')!==label)button.setAttribute('aria-label',label);
 const title=label??button.getAttribute('aria-label');if(title&&button.title!==title)button.title=title;
}
export function setTextIcon(button,name,text) {
 setIcon(button,name,text);button.classList.remove('hud-icon-button');button.replaceChildren(button.querySelector('.hud-icon'),document.createTextNode(' '+text));
}
/** #1616: a text button with an outline icon before (or after) its label; keeps the button's classes and aria-label. */
export function setLabelIcon(button,name,text,after=false) {
 if(!button)return;
 button.innerHTML=iconSvg(name);const icon=button.querySelector('.hud-icon');
 if(after)button.replaceChildren(document.createTextNode(text+' '),icon);else button.replaceChildren(icon,document.createTextNode(' '+text));
 button.dataset.hudIcon=name;
}
export function setPressed(button,on) {
 if(!button)return;
 if(button?.getAttribute('aria-pressed')!==String(!!on)){button.setAttribute('aria-pressed',!!on);button.classList.toggle('on',!!on)}
}
/** #3407: an on/off row in the settings: its label ends in PÅ or AV, like the chat's. */
export function setMenuSwitch(button,label,on) {
 if(!button)return;
 const text=button.querySelector('b'),words=`${label}: ${on?'PÅ':'AV'}`;
 if(text&&text.textContent!==words)text.textContent=words;
 button.setAttribute('aria-pressed',String(!!on));
}
/** #1116: touch choice buttons wrap only between words. A long Swedish compound ("spegelbelysningen") that does not fit
 * its grid column first steps the font down by up to TOUCH.choiceFit.shrink px, then takes the full width of the band
 * (both columns) at its own size, and only then shrinks further to TOUCH.choiceFit.minFont; the CSS overflow-wrap
 * fallback may split a word only when even that does not fit. */
export function fitChoiceLabels(container) {
 const over=b=>b.scrollWidth>b.clientWidth;
 for(const b of container?.querySelectorAll('button')??[]){
  Object.assign(b.style,{fontSize:'',gridColumn:'',overflowWrap:'normal'});
  const base=parseFloat(getComputedStyle(b).fontSize);
  const shrink=floor=>{let size=parseFloat(b.style.fontSize)||base;while(over(b)&&size>floor){size-=1;b.style.fontSize=size+'px';}};
  shrink(base-TOUCH.choiceFit.shrink);
  if(over(b)&&getComputedStyle(container).display==='grid'){b.style.fontSize='';b.style.gridColumn='1 / -1';shrink(TOUCH.choiceFit.minFont);}
  else shrink(TOUCH.choiceFit.minFont);
  if(over(b))b.style.overflowWrap='';
 }
}
export function initHudIcons() {
 // Close corners delegate to the panel's existing cancel/finish action.
 document.querySelectorAll('[data-close-target]').forEach(button=>button.addEventListener('click',()=>document.getElementById(button.dataset.closeTarget)?.click()));
 const ids={'measure-btn':'ruler','crouch-btn':'crouch','power-btn':'power','turn-btn':'rotate','bell-btn':'bell','jet-up':'up','jet-down':'down','jump-btn':'jump','web-btn':'web',pause:'pause','terminal-btn':'terminal'};
 for(const [id,icon] of Object.entries(ids))setIcon(document.getElementById(id),icon);
 // #1612: the touch help shows the buttons' own icons (the 🧎 emoji is Unicode 12 and an empty box on older phones)
 document.querySelectorAll('[data-help-icon]').forEach(el=>{el.innerHTML=iconSvg(el.dataset.helpIcon);});
 const panels='#book-panel, #poster-panel, #cal-panel, #clock-panel, #blind-panel, #sonos-panel, #draw-panel, #terminal, #rearrange-help, #update, #binder-view, #task-note';
 document.querySelectorAll(panels).forEach(el=>el.classList.add('hud-controls'));
 document.querySelectorAll('#hud button, '+panels.split(', ').map(p=>p+' button').join(', ')).forEach(b=>b.classList.add('hud-button'));
 document.querySelectorAll('button[aria-label="Stäng"]').forEach(b=>setIcon(b,'close'));
 for(const p of ['book','cal'])for(const [act,icon] of [['prev','left'],['next','right']])setIcon(document.querySelector('#'+p+'-panel [data-act='+act+']'),icon);
 for(const [act,icon] of [['prev','previous'],['next','next'],['down','volume-down'],['up','volume-up']])setIcon(document.querySelector('#sonos-panel [data-act='+act+']'),icon);
 for(const [act,icon] of [['back','rewind'],['fwd','forward']])setIcon(document.querySelector('#clock-panel [data-act='+act+']'),icon);
 // #1616: the 10-second seek buttons of the touch remote and the cinema player (were ⏪/⏩ emoji)
 document.querySelectorAll('[data-remote-seek], [data-cinema-seek]').forEach(b=>{const fwd=Number(b.dataset.remoteSeek??b.dataset.cinemaSeek)>0;setLabelIcon(b,fwd?'forward':'rewind','10 s',fwd);});
 const trash=document.querySelector('#poster-panel [data-act=throw]');setTextIcon(trash,'trash','Släng');
 for(const [id,icon] of [['jetpack','rocket'],['vacuum-hud','vacuum']]){const el=document.getElementById(id),holder=document.createElement('span');setIcon(holder,icon);holder.className='hud-indicator-icon';el.firstChild.replaceWith(holder)}
}
