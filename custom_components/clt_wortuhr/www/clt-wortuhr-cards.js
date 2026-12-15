/**
 * @license
 * Copyright 2019 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const t=globalThis,e=t.ShadowRoot&&(void 0===t.ShadyCSS||t.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,s=Symbol(),i=new WeakMap;let r=class{constructor(t,e,i){if(this._$cssResult$=!0,i!==s)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e}get styleSheet(){let t=this.o;const s=this.t;if(e&&void 0===t){const e=void 0!==s&&1===s.length;e&&(t=i.get(s)),void 0===t&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),e&&i.set(s,t))}return t}toString(){return this.cssText}};const n=e?t=>t:t=>t instanceof CSSStyleSheet?(t=>{let e="";for(const s of t.cssRules)e+=s.cssText;return(t=>new r("string"==typeof t?t:t+"",void 0,s))(e)})(t):t,{is:o,defineProperty:a,getOwnPropertyDescriptor:c,getOwnPropertyNames:l,getOwnPropertySymbols:h,getPrototypeOf:d}=Object,p=globalThis,u=p.trustedTypes,m=u?u.emptyScript:"",_=p.reactiveElementPolyfillSupport,$=(t,e)=>t,g={toAttribute(t,e){switch(e){case Boolean:t=t?m:null;break;case Object:case Array:t=null==t?t:JSON.stringify(t)}return t},fromAttribute(t,e){let s=t;switch(e){case Boolean:s=null!==t;break;case Number:s=null===t?null:Number(t);break;case Object:case Array:try{s=JSON.parse(t)}catch(t){s=null}}return s}},b=(t,e)=>!o(t,e),y={attribute:!0,type:String,converter:g,reflect:!1,useDefault:!1,hasChanged:b};
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */Symbol.metadata??=Symbol("metadata"),p.litPropertyMetadata??=new WeakMap;let f=class extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,e=y){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(t)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(t,e),!e.noAccessor){const s=Symbol(),i=this.getPropertyDescriptor(t,s,e);void 0!==i&&a(this.prototype,t,i)}}static getPropertyDescriptor(t,e,s){const{get:i,set:r}=c(this.prototype,t)??{get(){return this[e]},set(t){this[e]=t}};return{get:i,set(e){const n=i?.call(this);r?.call(this,e),this.requestUpdate(t,n,s)},configurable:!0,enumerable:!0}}static getPropertyOptions(t){return this.elementProperties.get(t)??y}static _$Ei(){if(this.hasOwnProperty($("elementProperties")))return;const t=d(this);t.finalize(),void 0!==t.l&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties)}static finalize(){if(this.hasOwnProperty($("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty($("properties"))){const t=this.properties,e=[...l(t),...h(t)];for(const s of e)this.createProperty(s,t[s])}const t=this[Symbol.metadata];if(null!==t){const e=litPropertyMetadata.get(t);if(void 0!==e)for(const[t,s]of e)this.elementProperties.set(t,s)}this._$Eh=new Map;for(const[t,e]of this.elementProperties){const s=this._$Eu(t,e);void 0!==s&&this._$Eh.set(s,t)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(t){const e=[];if(Array.isArray(t)){const s=new Set(t.flat(1/0).reverse());for(const t of s)e.unshift(n(t))}else void 0!==t&&e.push(n(t));return e}static _$Eu(t,e){const s=e.attribute;return!1===s?void 0:"string"==typeof s?s:"string"==typeof t?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this))}addController(t){(this._$EO??=new Set).add(t),void 0!==this.renderRoot&&this.isConnected&&t.hostConnected?.()}removeController(t){this._$EO?.delete(t)}_$E_(){const t=new Map,e=this.constructor.elementProperties;for(const s of e.keys())this.hasOwnProperty(s)&&(t.set(s,this[s]),delete this[s]);t.size>0&&(this._$Ep=t)}createRenderRoot(){const s=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return((s,i)=>{if(e)s.adoptedStyleSheets=i.map(t=>t instanceof CSSStyleSheet?t:t.styleSheet);else for(const e of i){const i=document.createElement("style"),r=t.litNonce;void 0!==r&&i.setAttribute("nonce",r),i.textContent=e.cssText,s.appendChild(i)}})(s,this.constructor.elementStyles),s}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(t=>t.hostConnected?.())}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.())}attributeChangedCallback(t,e,s){this._$AK(t,s)}_$ET(t,e){const s=this.constructor.elementProperties.get(t),i=this.constructor._$Eu(t,s);if(void 0!==i&&!0===s.reflect){const r=(void 0!==s.converter?.toAttribute?s.converter:g).toAttribute(e,s.type);this._$Em=t,null==r?this.removeAttribute(i):this.setAttribute(i,r),this._$Em=null}}_$AK(t,e){const s=this.constructor,i=s._$Eh.get(t);if(void 0!==i&&this._$Em!==i){const t=s.getPropertyOptions(i),r="function"==typeof t.converter?{fromAttribute:t.converter}:void 0!==t.converter?.fromAttribute?t.converter:g;this._$Em=i;const n=r.fromAttribute(e,t.type);this[i]=n??this._$Ej?.get(i)??n,this._$Em=null}}requestUpdate(t,e,s,i=!1,r){if(void 0!==t){const n=this.constructor;if(!1===i&&(r=this[t]),s??=n.getPropertyOptions(t),!((s.hasChanged??b)(r,e)||s.useDefault&&s.reflect&&r===this._$Ej?.get(t)&&!this.hasAttribute(n._$Eu(t,s))))return;this.C(t,e,s)}!1===this.isUpdatePending&&(this._$ES=this._$EP())}C(t,e,{useDefault:s,reflect:i,wrapped:r},n){s&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,n??e??this[t]),!0!==r||void 0!==n)||(this._$AL.has(t)||(this.hasUpdated||s||(e=void 0),this._$AL.set(t,e)),!0===i&&this._$Em!==t&&(this._$Eq??=new Set).add(t))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(t){Promise.reject(t)}const t=this.scheduleUpdate();return null!=t&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(const[t,e]of this._$Ep)this[t]=e;this._$Ep=void 0}const t=this.constructor.elementProperties;if(t.size>0)for(const[e,s]of t){const{wrapped:t}=s,i=this[e];!0!==t||this._$AL.has(e)||void 0===i||this.C(e,void 0,s,i)}}let t=!1;const e=this._$AL;try{t=this.shouldUpdate(e),t?(this.willUpdate(e),this._$EO?.forEach(t=>t.hostUpdate?.()),this.update(e)):this._$EM()}catch(e){throw t=!1,this._$EM(),e}t&&this._$AE(e)}willUpdate(t){}_$AE(t){this._$EO?.forEach(t=>t.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(t)),this.updated(t)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return!0}update(t){this._$Eq&&=this._$Eq.forEach(t=>this._$ET(t,this[t])),this._$EM()}updated(t){}firstUpdated(t){}};f.elementStyles=[],f.shadowRootOptions={mode:"open"},f[$("elementProperties")]=new Map,f[$("finalized")]=new Map,_?.({ReactiveElement:f}),(p.reactiveElementVersions??=[]).push("2.1.2");
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const v=globalThis,w=t=>t,A=v.trustedTypes,k=A?A.createPolicy("lit-html",{createHTML:t=>t}):void 0,x="$lit$",E=`lit$${Math.random().toFixed(9).slice(2)}$`,S="?"+E,C=`<${S}>`,U=document,O=()=>U.createComment(""),P=t=>null===t||"object"!=typeof t&&"function"!=typeof t,T=Array.isArray,H="[ \t\n\f\r]",M=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,N=/-->/g,R=/>/g,z=RegExp(`>|${H}(?:([^\\s"'>=/]+)(${H}*=${H}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,"g"),D=/'/g,L=/"/g,j=/^(?:script|style|textarea|title)$/i,B=(t=>(e,...s)=>({_$litType$:t,strings:e,values:s}))(1),I=Symbol.for("lit-noChange"),W=Symbol.for("lit-nothing"),Z=new WeakMap,V=U.createTreeWalker(U,129);function q(t,e){if(!T(t)||!t.hasOwnProperty("raw"))throw Error("invalid template strings array");return void 0!==k?k.createHTML(e):e}const K=(t,e)=>{const s=t.length-1,i=[];let r,n=2===e?"<svg>":3===e?"<math>":"",o=M;for(let e=0;e<s;e++){const s=t[e];let a,c,l=-1,h=0;for(;h<s.length&&(o.lastIndex=h,c=o.exec(s),null!==c);)h=o.lastIndex,o===M?"!--"===c[1]?o=N:void 0!==c[1]?o=R:void 0!==c[2]?(j.test(c[2])&&(r=RegExp("</"+c[2],"g")),o=z):void 0!==c[3]&&(o=z):o===z?">"===c[0]?(o=r??M,l=-1):void 0===c[1]?l=-2:(l=o.lastIndex-c[2].length,a=c[1],o=void 0===c[3]?z:'"'===c[3]?L:D):o===L||o===D?o=z:o===N||o===R?o=M:(o=z,r=void 0);const d=o===z&&t[e+1].startsWith("/>")?" ":"";n+=o===M?s+C:l>=0?(i.push(a),s.slice(0,l)+x+s.slice(l)+E+d):s+E+(-2===l?e:d)}return[q(t,n+(t[s]||"<?>")+(2===e?"</svg>":3===e?"</math>":"")),i]};class F{constructor({strings:t,_$litType$:e},s){let i;this.parts=[];let r=0,n=0;const o=t.length-1,a=this.parts,[c,l]=K(t,e);if(this.el=F.createElement(c,s),V.currentNode=this.el.content,2===e||3===e){const t=this.el.content.firstChild;t.replaceWith(...t.childNodes)}for(;null!==(i=V.nextNode())&&a.length<o;){if(1===i.nodeType){if(i.hasAttributes())for(const t of i.getAttributeNames())if(t.endsWith(x)){const e=l[n++],s=i.getAttribute(t).split(E),o=/([.?@])?(.*)/.exec(e);a.push({type:1,index:r,name:o[2],strings:s,ctor:"."===o[1]?Y:"?"===o[1]?tt:"@"===o[1]?et:Q}),i.removeAttribute(t)}else t.startsWith(E)&&(a.push({type:6,index:r}),i.removeAttribute(t));if(j.test(i.tagName)){const t=i.textContent.split(E),e=t.length-1;if(e>0){i.textContent=A?A.emptyScript:"";for(let s=0;s<e;s++)i.append(t[s],O()),V.nextNode(),a.push({type:2,index:++r});i.append(t[e],O())}}}else if(8===i.nodeType)if(i.data===S)a.push({type:2,index:r});else{let t=-1;for(;-1!==(t=i.data.indexOf(E,t+1));)a.push({type:7,index:r}),t+=E.length-1}r++}}static createElement(t,e){const s=U.createElement("template");return s.innerHTML=t,s}}function J(t,e,s=t,i){if(e===I)return e;let r=void 0!==i?s._$Co?.[i]:s._$Cl;const n=P(e)?void 0:e._$litDirective$;return r?.constructor!==n&&(r?._$AO?.(!1),void 0===n?r=void 0:(r=new n(t),r._$AT(t,s,i)),void 0!==i?(s._$Co??=[])[i]=r:s._$Cl=r),void 0!==r&&(e=J(t,r._$AS(t,e.values),r,i)),e}class G{constructor(t,e){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){const{el:{content:e},parts:s}=this._$AD,i=(t?.creationScope??U).importNode(e,!0);V.currentNode=i;let r=V.nextNode(),n=0,o=0,a=s[0];for(;void 0!==a;){if(n===a.index){let e;2===a.type?e=new X(r,r.nextSibling,this,t):1===a.type?e=new a.ctor(r,a.name,a.strings,this,t):6===a.type&&(e=new st(r,this,t)),this._$AV.push(e),a=s[++o]}n!==a?.index&&(r=V.nextNode(),n++)}return V.currentNode=U,i}p(t){let e=0;for(const s of this._$AV)void 0!==s&&(void 0!==s.strings?(s._$AI(t,s,e),e+=s.strings.length-2):s._$AI(t[e])),e++}}class X{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,e,s,i){this.type=2,this._$AH=W,this._$AN=void 0,this._$AA=t,this._$AB=e,this._$AM=s,this.options=i,this._$Cv=i?.isConnected??!0}get parentNode(){let t=this._$AA.parentNode;const e=this._$AM;return void 0!==e&&11===t?.nodeType&&(t=e.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,e=this){t=J(this,t,e),P(t)?t===W||null==t||""===t?(this._$AH!==W&&this._$AR(),this._$AH=W):t!==this._$AH&&t!==I&&this._(t):void 0!==t._$litType$?this.$(t):void 0!==t.nodeType?this.T(t):(t=>T(t)||"function"==typeof t?.[Symbol.iterator])(t)?this.k(t):this._(t)}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t))}_(t){this._$AH!==W&&P(this._$AH)?this._$AA.nextSibling.data=t:this.T(U.createTextNode(t)),this._$AH=t}$(t){const{values:e,_$litType$:s}=t,i="number"==typeof s?this._$AC(t):(void 0===s.el&&(s.el=F.createElement(q(s.h,s.h[0]),this.options)),s);if(this._$AH?._$AD===i)this._$AH.p(e);else{const t=new G(i,this),s=t.u(this.options);t.p(e),this.T(s),this._$AH=t}}_$AC(t){let e=Z.get(t.strings);return void 0===e&&Z.set(t.strings,e=new F(t)),e}k(t){T(this._$AH)||(this._$AH=[],this._$AR());const e=this._$AH;let s,i=0;for(const r of t)i===e.length?e.push(s=new X(this.O(O()),this.O(O()),this,this.options)):s=e[i],s._$AI(r),i++;i<e.length&&(this._$AR(s&&s._$AB.nextSibling,i),e.length=i)}_$AR(t=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);t!==this._$AB;){const e=w(t).nextSibling;w(t).remove(),t=e}}setConnected(t){void 0===this._$AM&&(this._$Cv=t,this._$AP?.(t))}}class Q{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,e,s,i,r){this.type=1,this._$AH=W,this._$AN=void 0,this.element=t,this.name=e,this._$AM=i,this.options=r,s.length>2||""!==s[0]||""!==s[1]?(this._$AH=Array(s.length-1).fill(new String),this.strings=s):this._$AH=W}_$AI(t,e=this,s,i){const r=this.strings;let n=!1;if(void 0===r)t=J(this,t,e,0),n=!P(t)||t!==this._$AH&&t!==I,n&&(this._$AH=t);else{const i=t;let o,a;for(t=r[0],o=0;o<r.length-1;o++)a=J(this,i[s+o],e,o),a===I&&(a=this._$AH[o]),n||=!P(a)||a!==this._$AH[o],a===W?t=W:t!==W&&(t+=(a??"")+r[o+1]),this._$AH[o]=a}n&&!i&&this.j(t)}j(t){t===W?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"")}}class Y extends Q{constructor(){super(...arguments),this.type=3}j(t){this.element[this.name]=t===W?void 0:t}}class tt extends Q{constructor(){super(...arguments),this.type=4}j(t){this.element.toggleAttribute(this.name,!!t&&t!==W)}}class et extends Q{constructor(t,e,s,i,r){super(t,e,s,i,r),this.type=5}_$AI(t,e=this){if((t=J(this,t,e,0)??W)===I)return;const s=this._$AH,i=t===W&&s!==W||t.capture!==s.capture||t.once!==s.once||t.passive!==s.passive,r=t!==W&&(s===W||i);i&&this.element.removeEventListener(this.name,this,s),r&&this.element.addEventListener(this.name,this,t),this._$AH=t}handleEvent(t){"function"==typeof this._$AH?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t)}}class st{constructor(t,e,s){this.element=t,this.type=6,this._$AN=void 0,this._$AM=e,this.options=s}get _$AU(){return this._$AM._$AU}_$AI(t){J(this,t)}}const it=v.litHtmlPolyfillSupport;it?.(F,X),(v.litHtmlVersions??=[]).push("3.3.3");const rt=globalThis;
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */class nt extends f{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){const t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){const e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=((t,e,s)=>{const i=s?.renderBefore??e;let r=i._$litPart$;if(void 0===r){const t=s?.renderBefore??null;i._$litPart$=r=new X(e.insertBefore(O(),t),t,void 0,s??{})}return r._$AI(t),r})(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return I}}nt._$litElement$=!0,nt.finalized=!0,rt.litElementHydrateSupport?.({LitElement:nt});const ot=rt.litElementPolyfillSupport;ot?.({LitElement:nt}),(rt.litElementVersions??=[]).push("4.2.2");const at="clt_wortuhr",ct=[{key:"red",css:"#e53935",hs:[0,100]},{key:"green",css:"#43a047",hs:[120,100]},{key:"dark_blue",css:"#3949ab",hs:[240,100]},{key:"pink",css:"#d81b60",hs:[320,100]},{key:"white",css:"#f5f5f5",hs:[0,0]},{key:"light_blue",css:"#29b6f6",hs:[200,100]},{key:"yellow",css:"#fdd835",hs:[60,100]},{key:"rainbow",css:"conic-gradient(#e53935, #fdd835, #43a047, #29b6f6, #3949ab, #d81b60, #e53935)"}],lt=["normal","fade","matrix","slide"],ht=["de","de_sw","de_ba","de_sa","ch","ch_x","en","fr","it","nl","es"];function dt(t){return t.toUpperCase().replace("_"," ")}function pt(t,e){const s={buttons:{}};if(!e)return s;for(const i of Object.values(t.entities)){if(i.platform!==at||i.device_id!==e)continue;const t=i.entity_id.split(".")[0],r=i.translation_key??"";"light"===t?s.light=i.entity_id:"select"===t&&"transition"===r?s.transition=i.entity_id:"select"===t&&"region"===r?s.region=i.entity_id:"switch"===t&&"ldr"===r?s.ldr=i.entity_id:"button"===t&&r&&(s.buttons[r]=i.entity_id)}return s}function ut(t){return Object.values(t.entities).find(t=>t.platform===at&&t.device_id)?.device_id??void 0}const mt={de:{choose_device:"Im Karteneditor eine Uhr wählen.",no_entities:"Keine Entitäten zu dieser Uhr gefunden. Im Karteneditor eine andere Uhr wählen.",unavailable:"Nicht erreichbar",assumed:"angenommen",assumed_hint:"Die Uhr meldet keinen Zustand. Abweichungen über das Menü abgleichen.",sync:"Zustand abgleichen",sync_hint:"Korrigiert nur, was Home Assistant annimmt. Es wird nichts gesendet.",save:"Übernehmen",on:"An",power:"Ein/Aus",brighter:"Heller",darker:"Dunkler",ldr:"Lichtsensor (automatisch)",seconds:"Sekunden",seconds_hint:"Zeigt kurz die Sekunden",color:"Farbe",transition:"Übergang",level:"Helligkeitsstufe",region:"Region",mode:"Mode",mode_hint:"Öffnet das Einstellungsmenü der Uhr, Zeit schließt es",time:"Zeit",hour:"Std",minute:"Min",device:"Uhr",name:"Name (optional)",show_time:"Tasten zum Stellen der Uhrzeit zeigen"},en:{choose_device:"Choose a clock in the card editor.",no_entities:"No entities found for this clock. Choose another clock in the card editor.",unavailable:"Unavailable",assumed:"assumed",assumed_hint:"The clock reports no state. Correct differences from the menu.",sync:"Correct state",sync_hint:"Only corrects what Home Assistant assumes. Nothing is sent.",save:"Apply",on:"On",power:"Power",brighter:"Brighter",darker:"Darker",ldr:"Light sensor (automatic)",seconds:"Seconds",seconds_hint:"Shows the seconds briefly",color:"Color",transition:"Transition",level:"Brightness level",region:"Region",mode:"Mode",mode_hint:"Opens the clock's settings menu, Time closes it",time:"Time",hour:"Hr",minute:"Min",device:"Clock",name:"Name (optional)",show_time:"Show time setting keys"}};function _t(t,e){const s=t?.language?.startsWith("de")?"de":"en";return mt[s][e]??e}class $t extends nt{constructor(){super(...arguments),this._syncOpen=!1,this._busy=new Set}static getConfigElement(){return document.createElement("clt-wortuhr-card-editor")}static getStubConfig(t){return{device_id:ut(t),show_time:!0}}setConfig(t){this._config={show_time:!0,...t}}getCardSize(){return 8}getGridOptions(){return{columns:12,min_columns:6,rows:"auto"}}disconnectedCallback(){window.clearTimeout(this._errorTimer),super.disconnectedCallback()}async _run(t,e,s,i){if(this.hass&&!this._busy.has(t)){this._busy=new Set(this._busy).add(t);try{await this.hass.callService(e,s,i)}catch(t){this._showError(t)}finally{const e=new Set(this._busy);e.delete(t),this._busy=e}}}_showError(t){const e=t?.message;this._error=e||String(t),window.clearTimeout(this._errorTimer),this._errorTimer=window.setTimeout(()=>this._error=void 0,6e3)}_press(t){const e=pt(this.hass,this._config?.device_id).buttons[t];e&&this._run(t,"button","press",{entity_id:e})}_state(t){return this._busy.has(t)?"busy":""}_empty(t){return B`<ha-card>
      <div class="empty">
        <span class="empty-icon"><ha-icon icon="mdi:clock-digital"></ha-icon></span>
        <span>${t}</span>
      </div>
    </ha-card>`}render(){if(!this.hass||!this._config)return W;if(!this._config.device_id)return this._empty(_t(this.hass,"choose_device"));const t=pt(this.hass,this._config.device_id);if(!t.light)return this._empty(_t(this.hass,"no_entities"));const e=this.hass.states[t.light],s=!!(i=e)&&"unavailable"!==i.state;var i;const r="on"===e?.state,n=!!e?.attributes.assumed_state,o=function(t){const e=t?.attributes.clock_color;return ct.find(t=>t.key===e)}(e),a=function(t){if(t?.hs&&0!==t.hs[1])return`hsl(${t.hs[0]} ${Math.round(.7*t.hs[1])}% 55%)`}(o),c=t.transition?this.hass.states[t.transition]?.state:void 0,l=!!t.ldr&&"on"===this.hass.states[t.ldr]?.state,h=t.region?this.hass.states[t.region]?.state:void 0,d=e?.attributes.brightness_level??null,p=e?.attributes.brightness_steps??10,u=this._config.name||function(t,e){const s=e?t.devices[e]:void 0;return s?.name_by_user||s?.name||"CLT Wortuhr"}(this.hass,this._config.device_id);return B`
      <ha-card>
        <div class="card" style=${a?`--clt-accent:${a}`:""}>
          <div class="header">
            <span class="dot ${s?"ok":""}"></span>
            <span class="name">${u}</span>
            ${s&&n?B`<span class="assumed" title=${_t(this.hass,"assumed_hint")}>${_t(this.hass,"assumed")}</span>`:W}
            <button
              class="icon-btn"
              title=${_t(this.hass,"sync")}
              aria-label=${_t(this.hass,"sync")}
              aria-expanded=${this._syncOpen?"true":"false"}
              @click=${()=>this._syncOpen=!this._syncOpen}
            >
              <ha-icon icon="mdi:dots-vertical"></ha-icon>
            </button>
          </div>
          ${s?W:B`<p class="line status"><ha-icon icon="mdi:bluetooth-off"></ha-icon>${_t(this.hass,"unavailable")}</p>`}
          ${this._syncOpen?this._renderSync(r,o?.key,d,c,l,h,p):W}
          <div class="body ${s?"":"disabled"}">
            <div class="row four">
              ${this._config.show_time?B`<button
                    class="key ${this._state("time")}"
                    ?disabled=${this._busy.has("time")}
                    title=${_t(this.hass,"time")}
                    aria-label=${_t(this.hass,"time")}
                    @click=${()=>this._press("time")}
                  >
                    <ha-icon icon="mdi:clock-outline"></ha-icon>
                  </button>`:B`<span></span>`}
              <select
                class="key text region ${this._state("region")}"
                ?disabled=${this._busy.has("region")}
                title=${_t(this.hass,"region")}
                aria-label=${_t(this.hass,"region")}
                @change=${e=>t.region&&this._run("region","select","select_option",{entity_id:t.region,option:e.target.value})}
              >
                ${ht.map(t=>B`<option value=${t} ?selected=${t===h}>${dt(t)}</option>`)}
              </select>
              <button
                class="key text ${this._state("seconds")}"
                ?disabled=${this._busy.has("seconds")}
                title=${_t(this.hass,"seconds_hint")}
                @click=${()=>this._press("seconds")}
              >
                ${_t(this.hass,"seconds")}
              </button>
              <button
                class="key power ${r?"active":""} ${this._state("power")}"
                ?disabled=${this._busy.has("power")}
                aria-label=${_t(this.hass,"power")}
                aria-pressed=${r?"true":"false"}
                @click=${()=>this._run("power","light",r?"turn_off":"turn_on",{entity_id:t.light})}
              >
                <ha-icon icon="mdi:power"></ha-icon>
              </button>
            </div>

            <div class="panel colors">
              ${ct.map(e=>B`<button
                  class="swatch ${o?.key===e.key?"selected":""} ${this._state(`color_${e.key}`)}"
                  style="background:${e.css}"
                  ?disabled=${this._busy.has(`color_${e.key}`)}
                  aria-label=${e.key}
                  aria-pressed=${o?.key===e.key?"true":"false"}
                  @click=${()=>this._run(`color_${e.key}`,"light","turn_on",e.hs?{entity_id:t.light,hs_color:e.hs}:{entity_id:t.light,effect:"rainbow"})}
                ></button>`)}
            </div>

            <div class="panel row four">
              ${lt.map(e=>B`<button
                  class="key text ${c===e?"active":""} ${this._state(`transition_${e}`)}"
                  ?disabled=${this._busy.has(`transition_${e}`)}
                  aria-pressed=${c===e?"true":"false"}
                  @click=${()=>t.transition&&this._run(`transition_${e}`,"select","select_option",{entity_id:t.transition,option:e})}
                >
                  ${e[0].toUpperCase()+e.slice(1)}
                </button>`)}
            </div>

            <div class="row bottom ${this._config.show_time?"":"no-time"}">
              ${this._config.show_time?B`<div class="panel grid2">
                    ${[["hour_plus",`${_t(this.hass,"hour")} +`],["minute_plus",`${_t(this.hass,"minute")} +`],["hour_minus",`${_t(this.hass,"hour")} −`],["minute_minus",`${_t(this.hass,"minute")} −`]].map(([t,e])=>B`<button
                        class="key text ${this._state(t)}"
                        ?disabled=${this._busy.has(t)}
                        @click=${()=>this._press(t)}
                      >
                        ${e}
                      </button>`)}
                  </div>`:W}
              <div class="panel stack">
                <button
                  class="key ${this._state("brighter")}"
                  ?disabled=${this._busy.has("brighter")}
                  title=${_t(this.hass,"brighter")}
                  aria-label=${_t(this.hass,"brighter")}
                  @click=${()=>this._press("brighter")}
                >
                  <ha-icon icon="mdi:brightness-7"></ha-icon>
                </button>
                <button
                  class="key ${this._state("darker")}"
                  ?disabled=${this._busy.has("darker")}
                  title=${_t(this.hass,"darker")}
                  aria-label=${_t(this.hass,"darker")}
                  @click=${()=>this._press("darker")}
                >
                  <ha-icon icon="mdi:brightness-5"></ha-icon>
                </button>
              </div>
              <div class="panel stack">
                <button
                  class="key text ${l?"active":""} ${this._state("ldr")}"
                  ?disabled=${this._busy.has("ldr")}
                  title=${_t(this.hass,"ldr")}
                  aria-pressed=${l?"true":"false"}
                  @click=${()=>t.ldr&&this._run("ldr","switch","toggle",{entity_id:t.ldr})}
                >
                  LDR
                </button>
                <button
                  class="key text ${this._state("mode")}"
                  ?disabled=${this._busy.has("mode")}
                  title=${_t(this.hass,"mode_hint")}
                  @click=${()=>this._press("mode")}
                >
                  ${_t(this.hass,"mode")}
                </button>
              </div>
            </div>

            <div
              class="level"
              role="meter"
              aria-label=${_t(this.hass,"level")}
              aria-valuemin="0"
              aria-valuemax=${p}
              aria-valuenow=${d??0}
              title="${d??"?"}/${p}"
            >
              <div class="level-fill" style="transform:scaleX(${d?d/p:0})"></div>
            </div>
          </div>
          ${this._error?B`<p class="line error" role="status">
                <ha-icon icon="mdi:alert-circle-outline"></ha-icon>${this._error}
              </p>`:W}
        </div>
      </ha-card>
    `}_renderSync(t,e,s,i,r,n,o){return B`
      <form class="sync" @submit=${t=>{t.preventDefault();const e=t.target,s=new FormData(e),i={device_id:this._config.device_id,power:"on"===s.get("power"),ldr:"on"===s.get("ldr"),region:s.get("region"),color:s.get("color"),transition:s.get("transition")},r=Number(s.get("level"));r>=1&&(i.brightness_level=r),this._syncOpen=!1,this._run("sync","clt_wortuhr","set_assumed_state",i)}}>
        <p class="muted">${_t(this.hass,"sync_hint")}</p>
        <label class="check"><input type="checkbox" name="power" ?checked=${t} /> ${_t(this.hass,"on")}</label>
        <label class="check"><input type="checkbox" name="ldr" ?checked=${r} /> ${_t(this.hass,"ldr")}</label>
        <label class="field"
          >${_t(this.hass,"region")}
          <select name="region">
            ${ht.map(t=>B`<option value=${t} ?selected=${t===n}>${dt(t)}</option>`)}
          </select>
        </label>
        <label class="field"
          >${_t(this.hass,"color")}
          <select name="color">
            ${ct.map(t=>B`<option value=${t.key} ?selected=${t.key===e}>${t.key}</option>`)}
          </select>
        </label>
        <label class="field"
          >${_t(this.hass,"transition")}
          <select name="transition">
            ${lt.map(t=>B`<option value=${t} ?selected=${t===i}>${t}</option>`)}
          </select>
        </label>
        <label class="field"
          >${_t(this.hass,"level")}
          <input type="number" name="level" min="1" max=${o} .value=${s?String(s):""} />
        </label>
        <button type="submit" class="key text">${_t(this.hass,"save")}</button>
      </form>
    `}}var gt,bt;$t.properties={hass:{attribute:!1},_config:{state:!0},_syncOpen:{state:!0},_busy:{state:!0},_error:{state:!0}},$t.styles=((t,...e)=>{const i=1===t.length?t[0]:e.reduce((e,s,i)=>e+(t=>{if(!0===t._$cssResult$)return t.cssText;if("number"==typeof t)return t;throw Error("Value passed to 'css' function must be a 'css' function result: "+t+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(s)+t[i+1],t[0]);return new r(i,t,s)})`
    :host {
      --clt-accent: var(--primary-color);
      --clt-ease: cubic-bezier(0.16, 1, 0.3, 1);
      --clt-gap: 12px;
      --clt-key: 56px;
      --clt-hover: color-mix(in srgb, var(--primary-text-color) 6%, var(--card-background-color));
    }
    ha-card {
      padding: 16px;
    }
    .card {
      container-type: inline-size;
    }
    .empty {
      display: grid;
      grid-template-columns: auto 1fr;
      align-items: center;
      gap: 12px;
      color: var(--secondary-text-color);
    }
    .empty-icon {
      display: grid;
      place-items: center;
      width: 40px;
      height: 40px;
      border-radius: 50%;
      background: var(--secondary-background-color);
      color: var(--state-icon-color);
    }
    .header {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: var(--clt-gap);
    }
    .name {
      font-weight: 500;
      flex: 1;
      min-width: 0;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .muted {
      margin: 0;
      color: var(--secondary-text-color);
      font-size: 0.85em;
    }
    .assumed {
      padding: 0 8px;
      border-radius: 999px;
      box-shadow: inset 0 0 0 1px var(--divider-color);
      color: var(--secondary-text-color);
      font-size: 0.75em;
      line-height: 20px;
    }
    .dot {
      flex: none;
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--error-color);
    }
    .dot.ok {
      background: var(--success-color, var(--state-icon-color));
    }
    .line {
      display: flex;
      align-items: center;
      gap: 8px;
      margin: 0 0 var(--clt-gap);
      font-size: 0.85em;
      --mdc-icon-size: 18px;
    }
    .status {
      color: var(--secondary-text-color);
    }
    .error {
      margin: var(--clt-gap) 0 0;
      color: var(--error-color);
    }
    .body.disabled {
      opacity: 0.4;
      pointer-events: none;
    }
    .row {
      display: grid;
      gap: var(--clt-gap);
      margin-bottom: var(--clt-gap);
    }
    .four {
      grid-template-columns: repeat(4, minmax(0, 1fr));
    }
    .panel {
      background: var(--secondary-background-color);
      border-radius: 16px;
      padding: 12px;
      margin-bottom: var(--clt-gap);
    }
    .colors {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: var(--clt-gap);
      justify-items: center;
    }
    .bottom {
      grid-template-columns: 2fr 1fr 1fr;
      align-items: stretch;
    }
    .bottom.no-time {
      grid-template-columns: 1fr 1fr;
    }
    .grid2 {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
      margin: 0;
    }
    .stack {
      display: grid;
      gap: 8px;
      margin: 0;
    }
    button {
      font: inherit;
      color: inherit;
      cursor: pointer;
      border: none;
    }
    .key {
      min-height: 44px;
      min-width: 0;
      border-radius: 999px;
      background-color: var(--card-background-color);
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px var(--divider-color);
      display: flex;
      align-items: center;
      justify-content: center;
      transition:
        transform 200ms var(--clt-ease),
        opacity 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .key.text {
      font-weight: 500;
      font-size: 0.9em;
    }
    select.key {
      appearance: none;
      font: inherit;
      border: none;
      text-align: center;
      text-align-last: center;
      padding: 0 8px;
      cursor: pointer;
    }
    .key.active {
      background-color: color-mix(in srgb, var(--clt-accent) 24%, var(--card-background-color));
      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--clt-accent) 60%, transparent);
    }
    @media (hover: hover) {
      .key:not(.active):not(:disabled):hover {
        background-color: var(--clt-hover);
      }
      .key.active:not(:disabled):hover,
      .swatch:not(:disabled):hover {
        opacity: 0.85;
      }
    }
    .key:active,
    .swatch:active {
      transform: scale(0.97);
    }
    .key:disabled,
    .swatch:disabled {
      cursor: progress;
    }
    .key:focus-visible,
    .swatch:focus-visible,
    .icon-btn:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    .busy {
      animation: clt-busy 800ms ease-in-out infinite;
    }
    @keyframes clt-busy {
      50% {
        opacity: 0.45;
      }
    }
    .icon-btn {
      display: grid;
      place-items: center;
      background: none;
      padding: 4px;
      border-radius: 50%;
      color: var(--secondary-text-color);
    }
    .swatch {
      width: min(var(--clt-key), 100%);
      aspect-ratio: 1;
      border-radius: 50%;
      box-shadow: inset 0 0 0 1px var(--divider-color);
      transition:
        transform 200ms var(--clt-ease),
        opacity 200ms var(--clt-ease);
    }
    .swatch.selected {
      outline: 2px solid var(--primary-text-color);
      outline-offset: 3px;
    }
    .level {
      height: 4px;
      border-radius: 2px;
      background: var(--divider-color);
      overflow: hidden;
    }
    .level-fill {
      height: 100%;
      background-color: var(--clt-accent);
      transform-origin: left;
      transition:
        transform 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .sync {
      display: grid;
      gap: 8px;
      padding: 12px;
      margin-bottom: var(--clt-gap);
      border-radius: 16px;
      background: var(--secondary-background-color);
    }
    .sync .check {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .sync .field {
      display: grid;
      gap: 4px;
      font-size: 0.85em;
      color: var(--secondary-text-color);
    }
    .sync select,
    .sync input[type="number"] {
      font: inherit;
      font-size: 1rem;
      min-height: 36px;
      padding: 0 8px;
      border: none;
      border-radius: 8px;
      background-color: var(--card-background-color);
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px var(--divider-color);
    }
    @container (max-width: 320px) {
      .row,
      .colors {
        gap: 8px;
      }
      .panel {
        padding: 8px;
      }
      .four,
      .bottom,
      .bottom.no-time {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }
      .bottom .grid2 {
        grid-column: 1 / -1;
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .key,
      .swatch,
      .level-fill {
        transition: none;
      }
      .key:active,
      .swatch:active {
        transform: none;
      }
      .busy {
        animation: none;
        opacity: 0.6;
      }
    }
  `,gt="clt-wortuhr-remote-card",bt=$t,customElements.get(gt)||customElements.define(gt,bt),window.customCards=window.customCards||[],window.customCards.push({type:"clt-wortuhr-remote-card",name:"CLT Wortuhr – Fernbedienung",description:"Alle Tasten der CLT-Fernbedienung mit Zustandsanzeige.",preview:!0}),console.info("%c CLT-WORTUHR-CARDS %c 0.1.0 ","background:#3949ab;color:#fff","");
