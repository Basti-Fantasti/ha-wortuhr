/**
 * @license
 * Copyright 2019 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const t=globalThis,e=t.ShadowRoot&&(void 0===t.ShadyCSS||t.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,s=Symbol(),i=new WeakMap;let r=class{constructor(t,e,i){if(this._$cssResult$=!0,i!==s)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=t,this.t=e}get styleSheet(){let t=this.o;const s=this.t;if(e&&void 0===t){const e=void 0!==s&&1===s.length;e&&(t=i.get(s)),void 0===t&&((this.o=t=new CSSStyleSheet).replaceSync(this.cssText),e&&i.set(s,t))}return t}toString(){return this.cssText}};const o=(t,...e)=>{const i=1===t.length?t[0]:e.reduce((e,s,i)=>e+(t=>{if(!0===t._$cssResult$)return t.cssText;if("number"==typeof t)return t;throw Error("Value passed to 'css' function must be a 'css' function result: "+t+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(s)+t[i+1],t[0]);return new r(i,t,s)},n=e?t=>t:t=>t instanceof CSSStyleSheet?(t=>{let e="";for(const s of t.cssRules)e+=s.cssText;return(t=>new r("string"==typeof t?t:t+"",void 0,s))(e)})(t):t,{is:a,defineProperty:c,getOwnPropertyDescriptor:l,getOwnPropertyNames:d,getOwnPropertySymbols:h,getPrototypeOf:u}=Object,p=globalThis,m=p.trustedTypes,_=m?m.emptyScript:"",g=p.reactiveElementPolyfillSupport,f=(t,e)=>t,b={toAttribute(t,e){switch(e){case Boolean:t=t?_:null;break;case Object:case Array:t=null==t?t:JSON.stringify(t)}return t},fromAttribute(t,e){let s=t;switch(e){case Boolean:s=null!==t;break;case Number:s=null===t?null:Number(t);break;case Object:case Array:try{s=JSON.parse(t)}catch(t){s=null}}return s}},v=(t,e)=>!a(t,e),y={attribute:!0,type:String,converter:b,reflect:!1,useDefault:!1,hasChanged:v};
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */Symbol.metadata??=Symbol("metadata"),p.litPropertyMetadata??=new WeakMap;let $=class extends HTMLElement{static addInitializer(t){this._$Ei(),(this.l??=[]).push(t)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(t,e=y){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(t)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(t,e),!e.noAccessor){const s=Symbol(),i=this.getPropertyDescriptor(t,s,e);void 0!==i&&c(this.prototype,t,i)}}static getPropertyDescriptor(t,e,s){const{get:i,set:r}=l(this.prototype,t)??{get(){return this[e]},set(t){this[e]=t}};return{get:i,set(e){const o=i?.call(this);r?.call(this,e),this.requestUpdate(t,o,s)},configurable:!0,enumerable:!0}}static getPropertyOptions(t){return this.elementProperties.get(t)??y}static _$Ei(){if(this.hasOwnProperty(f("elementProperties")))return;const t=u(this);t.finalize(),void 0!==t.l&&(this.l=[...t.l]),this.elementProperties=new Map(t.elementProperties)}static finalize(){if(this.hasOwnProperty(f("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(f("properties"))){const t=this.properties,e=[...d(t),...h(t)];for(const s of e)this.createProperty(s,t[s])}const t=this[Symbol.metadata];if(null!==t){const e=litPropertyMetadata.get(t);if(void 0!==e)for(const[t,s]of e)this.elementProperties.set(t,s)}this._$Eh=new Map;for(const[t,e]of this.elementProperties){const s=this._$Eu(t,e);void 0!==s&&this._$Eh.set(s,t)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(t){const e=[];if(Array.isArray(t)){const s=new Set(t.flat(1/0).reverse());for(const t of s)e.unshift(n(t))}else void 0!==t&&e.push(n(t));return e}static _$Eu(t,e){const s=e.attribute;return!1===s?void 0:"string"==typeof s?s:"string"==typeof t?t.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(t=>this.enableUpdating=t),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(t=>t(this))}addController(t){(this._$EO??=new Set).add(t),void 0!==this.renderRoot&&this.isConnected&&t.hostConnected?.()}removeController(t){this._$EO?.delete(t)}_$E_(){const t=new Map,e=this.constructor.elementProperties;for(const s of e.keys())this.hasOwnProperty(s)&&(t.set(s,this[s]),delete this[s]);t.size>0&&(this._$Ep=t)}createRenderRoot(){const s=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return((s,i)=>{if(e)s.adoptedStyleSheets=i.map(t=>t instanceof CSSStyleSheet?t:t.styleSheet);else for(const e of i){const i=document.createElement("style"),r=t.litNonce;void 0!==r&&i.setAttribute("nonce",r),i.textContent=e.cssText,s.appendChild(i)}})(s,this.constructor.elementStyles),s}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(t=>t.hostConnected?.())}enableUpdating(t){}disconnectedCallback(){this._$EO?.forEach(t=>t.hostDisconnected?.())}attributeChangedCallback(t,e,s){this._$AK(t,s)}_$ET(t,e){const s=this.constructor.elementProperties.get(t),i=this.constructor._$Eu(t,s);if(void 0!==i&&!0===s.reflect){const r=(void 0!==s.converter?.toAttribute?s.converter:b).toAttribute(e,s.type);this._$Em=t,null==r?this.removeAttribute(i):this.setAttribute(i,r),this._$Em=null}}_$AK(t,e){const s=this.constructor,i=s._$Eh.get(t);if(void 0!==i&&this._$Em!==i){const t=s.getPropertyOptions(i),r="function"==typeof t.converter?{fromAttribute:t.converter}:void 0!==t.converter?.fromAttribute?t.converter:b;this._$Em=i;const o=r.fromAttribute(e,t.type);this[i]=o??this._$Ej?.get(i)??o,this._$Em=null}}requestUpdate(t,e,s,i=!1,r){if(void 0!==t){const o=this.constructor;if(!1===i&&(r=this[t]),s??=o.getPropertyOptions(t),!((s.hasChanged??v)(r,e)||s.useDefault&&s.reflect&&r===this._$Ej?.get(t)&&!this.hasAttribute(o._$Eu(t,s))))return;this.C(t,e,s)}!1===this.isUpdatePending&&(this._$ES=this._$EP())}C(t,e,{useDefault:s,reflect:i,wrapped:r},o){s&&!(this._$Ej??=new Map).has(t)&&(this._$Ej.set(t,o??e??this[t]),!0!==r||void 0!==o)||(this._$AL.has(t)||(this.hasUpdated||s||(e=void 0),this._$AL.set(t,e)),!0===i&&this._$Em!==t&&(this._$Eq??=new Set).add(t))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(t){Promise.reject(t)}const t=this.scheduleUpdate();return null!=t&&await t,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(const[t,e]of this._$Ep)this[t]=e;this._$Ep=void 0}const t=this.constructor.elementProperties;if(t.size>0)for(const[e,s]of t){const{wrapped:t}=s,i=this[e];!0!==t||this._$AL.has(e)||void 0===i||this.C(e,void 0,s,i)}}let t=!1;const e=this._$AL;try{t=this.shouldUpdate(e),t?(this.willUpdate(e),this._$EO?.forEach(t=>t.hostUpdate?.()),this.update(e)):this._$EM()}catch(e){throw t=!1,this._$EM(),e}t&&this._$AE(e)}willUpdate(t){}_$AE(t){this._$EO?.forEach(t=>t.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(t)),this.updated(t)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(t){return!0}update(t){this._$Eq&&=this._$Eq.forEach(t=>this._$ET(t,this[t])),this._$EM()}updated(t){}firstUpdated(t){}};$.elementStyles=[],$.shadowRootOptions={mode:"open"},$[f("elementProperties")]=new Map,$[f("finalized")]=new Map,g?.({ReactiveElement:$}),(p.reactiveElementVersions??=[]).push("2.1.2");
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const w=globalThis,x=t=>t,k=w.trustedTypes,A=k?k.createPolicy("lit-html",{createHTML:t=>t}):void 0,E="$lit$",S=`lit$${Math.random().toFixed(9).slice(2)}$`,C="?"+S,T=`<${C}>`,U=document,O=()=>U.createComment(""),P=t=>null===t||"object"!=typeof t&&"function"!=typeof t,R=Array.isArray,H="[ \t\n\f\r]",M=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,z=/-->/g,N=/>/g,L=RegExp(`>|${H}(?:([^\\s"'>=/]+)(${H}*=${H}*(?:[^ \t\n\f\r"'\`<>=]|("|')|))|$)`,"g"),D=/'/g,B=/"/g,j=/^(?:script|style|textarea|title)$/i,I=(t=>(e,...s)=>({_$litType$:t,strings:e,values:s}))(1),W=Symbol.for("lit-noChange"),q=Symbol.for("lit-nothing"),V=new WeakMap,Z=U.createTreeWalker(U,129);function G(t,e){if(!R(t)||!t.hasOwnProperty("raw"))throw Error("invalid template strings array");return void 0!==A?A.createHTML(e):e}const K=(t,e)=>{const s=t.length-1,i=[];let r,o=2===e?"<svg>":3===e?"<math>":"",n=M;for(let e=0;e<s;e++){const s=t[e];let a,c,l=-1,d=0;for(;d<s.length&&(n.lastIndex=d,c=n.exec(s),null!==c);)d=n.lastIndex,n===M?"!--"===c[1]?n=z:void 0!==c[1]?n=N:void 0!==c[2]?(j.test(c[2])&&(r=RegExp("</"+c[2],"g")),n=L):void 0!==c[3]&&(n=L):n===L?">"===c[0]?(n=r??M,l=-1):void 0===c[1]?l=-2:(l=n.lastIndex-c[2].length,a=c[1],n=void 0===c[3]?L:'"'===c[3]?B:D):n===B||n===D?n=L:n===z||n===N?n=M:(n=L,r=void 0);const h=n===L&&t[e+1].startsWith("/>")?" ":"";o+=n===M?s+T:l>=0?(i.push(a),s.slice(0,l)+E+s.slice(l)+S+h):s+S+(-2===l?e:h)}return[G(t,o+(t[s]||"<?>")+(2===e?"</svg>":3===e?"</math>":"")),i]};class F{constructor({strings:t,_$litType$:e},s){let i;this.parts=[];let r=0,o=0;const n=t.length-1,a=this.parts,[c,l]=K(t,e);if(this.el=F.createElement(c,s),Z.currentNode=this.el.content,2===e||3===e){const t=this.el.content.firstChild;t.replaceWith(...t.childNodes)}for(;null!==(i=Z.nextNode())&&a.length<n;){if(1===i.nodeType){if(i.hasAttributes())for(const t of i.getAttributeNames())if(t.endsWith(E)){const e=l[o++],s=i.getAttribute(t).split(S),n=/([.?@])?(.*)/.exec(e);a.push({type:1,index:r,name:n[2],strings:s,ctor:"."===n[1]?tt:"?"===n[1]?et:"@"===n[1]?st:Q}),i.removeAttribute(t)}else t.startsWith(S)&&(a.push({type:6,index:r}),i.removeAttribute(t));if(j.test(i.tagName)){const t=i.textContent.split(S),e=t.length-1;if(e>0){i.textContent=k?k.emptyScript:"";for(let s=0;s<e;s++)i.append(t[s],O()),Z.nextNode(),a.push({type:2,index:++r});i.append(t[e],O())}}}else if(8===i.nodeType)if(i.data===C)a.push({type:2,index:r});else{let t=-1;for(;-1!==(t=i.data.indexOf(S,t+1));)a.push({type:7,index:r}),t+=S.length-1}r++}}static createElement(t,e){const s=U.createElement("template");return s.innerHTML=t,s}}function Y(t,e,s=t,i){if(e===W)return e;let r=void 0!==i?s._$Co?.[i]:s._$Cl;const o=P(e)?void 0:e._$litDirective$;return r?.constructor!==o&&(r?._$AO?.(!1),void 0===o?r=void 0:(r=new o(t),r._$AT(t,s,i)),void 0!==i?(s._$Co??=[])[i]=r:s._$Cl=r),void 0!==r&&(e=Y(t,r._$AS(t,e.values),r,i)),e}class J{constructor(t,e){this._$AV=[],this._$AN=void 0,this._$AD=t,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(t){const{el:{content:e},parts:s}=this._$AD,i=(t?.creationScope??U).importNode(e,!0);Z.currentNode=i;let r=Z.nextNode(),o=0,n=0,a=s[0];for(;void 0!==a;){if(o===a.index){let e;2===a.type?e=new X(r,r.nextSibling,this,t):1===a.type?e=new a.ctor(r,a.name,a.strings,this,t):6===a.type&&(e=new it(r,this,t)),this._$AV.push(e),a=s[++n]}o!==a?.index&&(r=Z.nextNode(),o++)}return Z.currentNode=U,i}p(t){let e=0;for(const s of this._$AV)void 0!==s&&(void 0!==s.strings?(s._$AI(t,s,e),e+=s.strings.length-2):s._$AI(t[e])),e++}}class X{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(t,e,s,i){this.type=2,this._$AH=q,this._$AN=void 0,this._$AA=t,this._$AB=e,this._$AM=s,this.options=i,this._$Cv=i?.isConnected??!0}get parentNode(){let t=this._$AA.parentNode;const e=this._$AM;return void 0!==e&&11===t?.nodeType&&(t=e.parentNode),t}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(t,e=this){t=Y(this,t,e),P(t)?t===q||null==t||""===t?(this._$AH!==q&&this._$AR(),this._$AH=q):t!==this._$AH&&t!==W&&this._(t):void 0!==t._$litType$?this.$(t):void 0!==t.nodeType?this.T(t):(t=>R(t)||"function"==typeof t?.[Symbol.iterator])(t)?this.k(t):this._(t)}O(t){return this._$AA.parentNode.insertBefore(t,this._$AB)}T(t){this._$AH!==t&&(this._$AR(),this._$AH=this.O(t))}_(t){this._$AH!==q&&P(this._$AH)?this._$AA.nextSibling.data=t:this.T(U.createTextNode(t)),this._$AH=t}$(t){const{values:e,_$litType$:s}=t,i="number"==typeof s?this._$AC(t):(void 0===s.el&&(s.el=F.createElement(G(s.h,s.h[0]),this.options)),s);if(this._$AH?._$AD===i)this._$AH.p(e);else{const t=new J(i,this),s=t.u(this.options);t.p(e),this.T(s),this._$AH=t}}_$AC(t){let e=V.get(t.strings);return void 0===e&&V.set(t.strings,e=new F(t)),e}k(t){R(this._$AH)||(this._$AH=[],this._$AR());const e=this._$AH;let s,i=0;for(const r of t)i===e.length?e.push(s=new X(this.O(O()),this.O(O()),this,this.options)):s=e[i],s._$AI(r),i++;i<e.length&&(this._$AR(s&&s._$AB.nextSibling,i),e.length=i)}_$AR(t=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);t!==this._$AB;){const e=x(t).nextSibling;x(t).remove(),t=e}}setConnected(t){void 0===this._$AM&&(this._$Cv=t,this._$AP?.(t))}}class Q{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(t,e,s,i,r){this.type=1,this._$AH=q,this._$AN=void 0,this.element=t,this.name=e,this._$AM=i,this.options=r,s.length>2||""!==s[0]||""!==s[1]?(this._$AH=Array(s.length-1).fill(new String),this.strings=s):this._$AH=q}_$AI(t,e=this,s,i){const r=this.strings;let o=!1;if(void 0===r)t=Y(this,t,e,0),o=!P(t)||t!==this._$AH&&t!==W,o&&(this._$AH=t);else{const i=t;let n,a;for(t=r[0],n=0;n<r.length-1;n++)a=Y(this,i[s+n],e,n),a===W&&(a=this._$AH[n]),o||=!P(a)||a!==this._$AH[n],a===q?t=q:t!==q&&(t+=(a??"")+r[n+1]),this._$AH[n]=a}o&&!i&&this.j(t)}j(t){t===q?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,t??"")}}class tt extends Q{constructor(){super(...arguments),this.type=3}j(t){this.element[this.name]=t===q?void 0:t}}class et extends Q{constructor(){super(...arguments),this.type=4}j(t){this.element.toggleAttribute(this.name,!!t&&t!==q)}}class st extends Q{constructor(t,e,s,i,r){super(t,e,s,i,r),this.type=5}_$AI(t,e=this){if((t=Y(this,t,e,0)??q)===W)return;const s=this._$AH,i=t===q&&s!==q||t.capture!==s.capture||t.once!==s.once||t.passive!==s.passive,r=t!==q&&(s===q||i);i&&this.element.removeEventListener(this.name,this,s),r&&this.element.addEventListener(this.name,this,t),this._$AH=t}handleEvent(t){"function"==typeof this._$AH?this._$AH.call(this.options?.host??this.element,t):this._$AH.handleEvent(t)}}class it{constructor(t,e,s){this.element=t,this.type=6,this._$AN=void 0,this._$AM=e,this.options=s}get _$AU(){return this._$AM._$AU}_$AI(t){Y(this,t)}}const rt=w.litHtmlPolyfillSupport;rt?.(F,X),(w.litHtmlVersions??=[]).push("3.3.3");const ot=globalThis;
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */let nt=class extends ${constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){const t=super.createRenderRoot();return this.renderOptions.renderBefore??=t.firstChild,t}update(t){const e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(t),this._$Do=((t,e,s)=>{const i=s?.renderBefore??e;let r=i._$litPart$;if(void 0===r){const t=s?.renderBefore??null;i._$litPart$=r=new X(e.insertBefore(O(),t),t,void 0,s??{})}return r._$AI(t),r})(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return W}};nt._$litElement$=!0,nt.finalized=!0,ot.litElementHydrateSupport?.({LitElement:nt});const at=ot.litElementPolyfillSupport;at?.({LitElement:nt}),(ot.litElementVersions??=[]).push("4.2.2");
/**
 * @license
 * Copyright 2017 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */
const ct=1,lt=3,dt=4;class ht{constructor(t){}get _$AU(){return this._$AM._$AU}_$AT(t,e,s){this._$Ct=t,this._$AM=e,this._$Ci=s}_$AS(t,e){return this.update(t,e)}update(t,e){return this.render(...e)}}
/**
 * @license
 * Copyright 2020 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */const ut={},pt=(t=>(...e)=>({_$litDirective$:t,values:e}))(class extends ht{constructor(t){if(super(t),t.type!==lt&&t.type!==ct&&t.type!==dt)throw Error("The `live` directive is not allowed on child or event bindings");if(!(t=>void 0===t.strings)(t))throw Error("`live` bindings can only contain a single expression")}render(t){return t}update(t,[e]){if(e===W||e===q)return e;const s=t.element,i=t.name;if(t.type===lt){if(e===s[i])return W}else if(t.type===dt){if(!!e===s.hasAttribute(i))return W}else if(t.type===ct&&s.getAttribute(i)===e+"")return W;return((t,e=ut)=>{t._$AH=e;
/**
 * @license
 * Copyright 2020 Google LLC
 * SPDX-License-Identifier: BSD-3-Clause
 */})(t),e}}),mt="clt_wortuhr",_t=[{key:"red",css:"#e53935",hs:[0,100]},{key:"green",css:"#43a047",hs:[120,100]},{key:"dark_blue",css:"#3949ab",hs:[240,100]},{key:"pink",css:"#d81b60",hs:[320,100]},{key:"white",css:"#f5f5f5",hs:[0,0]},{key:"light_blue",css:"#29b6f6",hs:[200,100]},{key:"yellow",css:"#fdd835",hs:[60,100]},{key:"rainbow",css:"conic-gradient(#e53935, #fdd835, #43a047, #29b6f6, #3949ab, #d81b60, #e53935)"}],gt=["normal","fade","matrix","slide"];function ft(t){return t[0].toUpperCase()+t.slice(1)}const bt=["de","de_sw","de_ba","de_sa","ch","ch_x","en","fr","it","nl","es"];function vt(t){return t.toUpperCase().replace("_"," ")}class yt{constructor(){this._result={buttons:{}}}get(t,e){return t.entities===this._entities&&e===this._deviceId||(this._entities=t.entities,this._deviceId=e,this._result=function(t,e){const s={buttons:{}};if(!e)return s;for(const i of Object.values(t.entities)){if(i.platform!==mt||i.device_id!==e)continue;const t=i.entity_id.split(".")[0],r=i.translation_key??"";"light"===t?s.light=i.entity_id:"select"===t&&"transition"===r?s.transition=i.entity_id:"select"===t&&"region"===r?s.region=i.entity_id:"switch"===t&&"ldr"===r?s.ldr=i.entity_id:"button"===t&&r&&(s.buttons[r]=i.entity_id)}return s}(t,e)),this._result}}const $t=["brighter","darker"];function wt(t,e,s){return!t||!e||(t.entities!==e.entities||t.devices!==e.devices||t.language!==e.language||t.themes!==e.themes||s.some(s=>void 0!==s&&t.states[s]!==e.states[s]))}function xt(t){return Object.values(t.entities??{}).find(t=>t.platform===mt&&t.device_id)?.device_id??void 0}function kt(t,e){const s=e?t.devices[e]:void 0;return s?.name_by_user||s?.name||"CLT Wortuhr"}function At(t){const e=t?.attributes.clock_color;return _t.find(t=>t.key===e)}function Et(t){if(t?.hs&&0!==t.hs[1])return`hsl(${t.hs[0]} ${Math.round(.7*t.hs[1])}% 55%)`}function St(t){return!!t&&"unavailable"!==t.state}class Ct{async text(t,e){return t?.loadBackendTranslation&&!this._loaded&&(this._loaded=t.loadBackendTranslation("exceptions",mt).catch(()=>{})),function(t,e,s){const i=e??{};if(i.translation_key){const e=`component.${i.translation_domain??mt}.exceptions.${i.translation_key}.message`;for(const r of[t?.localize,s]){const t=r?.(e,i.translation_placeholders);if(t)return t}}return i.message||Ut(t,"error_unknown")}(t,e,await this._loaded)}}const Tt={de:{choose_device:"Im Karteneditor eine Uhr wählen.",no_entities:"Keine Entitäten zu dieser Uhr gefunden. Im Karteneditor eine andere Uhr wählen.",unavailable:"Nicht erreichbar",assumed:"angenommen",assumed_state:"angenommener Zustand",assumed_hint:"Die Uhr meldet keinen Zustand. Abweichungen über das Menü abgleichen.",sync:"Zustand abgleichen",sync_hint:"Korrigiert nur, was Home Assistant annimmt. Es wird nichts gesendet.",save:"Übernehmen",on:"An",power:"Ein/Aus",brighter:"Heller",darker:"Dunkler",ldr:"Lichtsensor (automatisch)",seconds:"Sekunden",seconds_hint:"Zeigt kurz die Sekunden",color:"Farbe",transition:"Übergang",level:"Helligkeitsstufe",region:"Region",mode:"Mode",mode_hint:"Öffnet das Einstellungsmenü der Uhr, Zeit schließt es",time:"Zeit",hour:"Std",minute:"Min",device:"Uhr",name:"Name (optional)",name_helper:"Leer lassen, um den Gerätenamen zu zeigen.",show_time:"Tasten zum Stellen der Uhrzeit zeigen",unchanged:"unverändert",off:"Aus",open_remote:"Fernbedienung öffnen",close:"Schließen",error_unknown:"Befehl fehlgeschlagen.",color_red:"Rot",color_green:"Grün",color_dark_blue:"Dunkelblau",color_pink:"Pink",color_white:"Weiß",color_light_blue:"Hellblau",color_yellow:"Gelb",color_rainbow:"Regenbogen"},en:{choose_device:"Choose a clock in the card editor.",no_entities:"No entities found for this clock. Choose another clock in the card editor.",unavailable:"Unavailable",assumed:"assumed",assumed_state:"assumed state",assumed_hint:"The clock reports no state. Correct differences from the menu.",sync:"Correct state",sync_hint:"Only corrects what Home Assistant assumes. Nothing is sent.",save:"Apply",on:"On",power:"Power",brighter:"Brighter",darker:"Darker",ldr:"Light sensor (automatic)",seconds:"Seconds",seconds_hint:"Shows the seconds briefly",color:"Color",transition:"Transition",level:"Brightness level",region:"Region",mode:"Mode",mode_hint:"Opens the clock's settings menu, Time closes it",time:"Time",hour:"Hr",minute:"Min",device:"Clock",name:"Name (optional)",name_helper:"Leave empty to show the device name.",show_time:"Show time setting keys",unchanged:"unchanged",off:"Off",open_remote:"Open remote",close:"Close",error_unknown:"Command failed.",color_red:"Red",color_green:"Green",color_dark_blue:"Dark blue",color_pink:"Pink",color_white:"White",color_light_blue:"Light blue",color_yellow:"Yellow",color_rainbow:"Rainbow"}};function Ut(t,e){const s=t?.language?.startsWith("de")?"de":"en";return Tt[s][e]??e}class Ot extends nt{constructor(){super(...arguments),this._syncOpen=!1,this._busy=new Set,this._errorTexts=new Ct,this._lookup=new yt}static getConfigElement(){return document.createElement("clt-wortuhr-card-editor")}static getStubConfig(t){const e=xt(t);return e?{device_id:e,show_time:!0}:{show_time:!0}}setConfig(t){if(!t||"object"!=typeof t)throw new Error("Invalid configuration");if(void 0!==t.device_id&&"string"!=typeof t.device_id)throw new Error("device_id must be a string");if(void 0!==t.name&&"string"!=typeof t.name)throw new Error("name must be a string");if(void 0!==t.show_time&&"boolean"!=typeof t.show_time)throw new Error("show_time must be true or false");this._config={show_time:!0,...t}}getCardSize(){return 8}getGridOptions(){return{columns:12,min_columns:6,rows:"auto"}}disconnectedCallback(){window.clearTimeout(this._errorTimer),this._error=void 0,super.disconnectedCallback()}_entities(){return this._lookup.get(this.hass,this._config?.device_id)}shouldUpdate(t){return!t.has("hass")||t.size>1||(!this.hass||wt(t.get("hass"),this.hass,[(e=this._entities()).light,e.transition,e.region,e.ldr,...$t.map(t=>e.buttons[t])]));var e}updated(){const t=this.renderRoot.querySelector("select.region"),e=this.hass?this._entities().region:void 0;if(!t||!e||this._busy.has("region"))return;const s=this.hass?.states[e]?.state??"";t.value===s||""!==s&&![...t.options].some(t=>t.value===s)||(t.value=s)}async _run(t,e,s,i){if(!this.hass||this._busy.has(t))return!1;this._busy=new Set(this._busy).add(t);try{return await this.hass.callService(e,s,i,void 0,!1),!0}catch(t){return await this._showError(t),!1}finally{const e=new Set(this._busy);e.delete(t),this._busy=e}}async _showError(t){this._error=await this._errorTexts.text(this.hass,t),window.clearTimeout(this._errorTimer),this._errorTimer=window.setTimeout(()=>this._error=void 0,6e3)}_press(t){const e=this._entities().buttons[t];e&&this._run(t,"button","press",{entity_id:e})}_key(t,e){const s=this._busy.has(t),i=["key",void 0!==e.text?"text":"",e.pressed?"active":"",s?"busy":"",e.extraClass??""].join(" ");return I`<button
      class=${i}
      ?disabled=${!!e.disabled}
      aria-disabled=${s?"true":"false"}
      aria-label=${void 0===e.text&&e.label?e.label:q}
      aria-pressed=${void 0===e.pressed?q:e.pressed?"true":"false"}
      title=${e.label??q}
      @click=${e.run}
    >
      ${e.icon?I`<ha-icon icon=${e.icon}></ha-icon>`:e.text}
    </button>`}_button(t,e,s){return this._key(e,{...s,disabled:(i=this.hass,r=t.buttons[e],!r||"unavailable"===i.states[r]?.state),run:()=>this._press(e)});var i,r}_empty(t){return I`<ha-card>
      <div class="empty">
        <span class="empty-icon"><ha-icon icon="mdi:clock-digital"></ha-icon></span>
        <span>${t}</span>
      </div>
    </ha-card>`}render(){if(!this.hass||!this._config)return q;if(!this._config.device_id)return this._empty(Ut(this.hass,"choose_device"));const t=this._entities(),e=t.light;if(!e)return this._empty(Ut(this.hass,"no_entities"));const s=this.hass,i=s.states[e],r=St(i),o="on"===i?.state,n=!!i?.attributes.assumed_state,a=At(i),c=Et(a),l=t.transition?s.states[t.transition]?.state:void 0,d=!!t.ldr&&"on"===s.states[t.ldr]?.state,h=t.region?s.states[t.region]?.state:void 0,u=i?.attributes.brightness_level??null,p=i?.attributes.brightness_steps??10,m=this._config.name||kt(s,this._config.device_id),_=this._busy.has("region");return I`
      <ha-card>
        <div class="card" style=${c?`--clt-accent:${c}`:""}>
          <div class="header">
            <span class="dot ${r?"ok":""}"></span>
            <span class="name">${m}</span>
            ${r&&n?I`<span class="assumed" title=${Ut(s,"assumed_hint")} aria-describedby="assumed-hint"
                    >${Ut(s,"assumed")}</span
                  ><span id="assumed-hint" class="sr-only">${Ut(s,"assumed_hint")}</span>`:q}
            <button
              class="icon-btn"
              title=${Ut(s,"sync")}
              aria-label=${Ut(s,"sync")}
              aria-expanded=${this._syncOpen?"true":"false"}
              @click=${()=>this._syncOpen=!this._syncOpen}
            >
              <ha-icon icon="mdi:dots-vertical"></ha-icon>
            </button>
          </div>
          ${r?q:I`<p class="line status"><ha-icon icon="mdi:bluetooth-off"></ha-icon>${Ut(s,"unavailable")}</p>`}
          ${this._syncOpen?this._renderSync(o,a?.key,u,l,d,h,p):q}
          <div class="body ${r?"":"disabled"}" ?inert=${!r}>
            <div class="row four">
              ${this._config.show_time?this._button(t,"time",{icon:"mdi:clock-outline",label:Ut(s,"time")}):I`<span></span>`}
              <select
                class="key text region ${_?"busy":""}"
                ?disabled=${!t.region}
                aria-disabled=${_?"true":"false"}
                title=${Ut(s,"region")}
                aria-label=${Ut(s,"region")}
                .value=${_?W:pt(h??"")}
                @change=${e=>t.region&&this._run("region","select","select_option",{entity_id:t.region,option:e.target.value})}
              >
                <option value="" hidden ?selected=${!h}></option>
                ${bt.map(t=>I`<option value=${t} ?selected=${t===h}>${vt(t)}</option>`)}
              </select>
              ${this._button(t,"seconds",{text:Ut(s,"seconds"),label:Ut(s,"seconds_hint")})}
              ${this._key("power",{icon:"mdi:power",label:Ut(s,"power"),pressed:o,extraClass:"power",run:()=>this._run("power","light",o?"turn_off":"turn_on",{entity_id:e})})}
            </div>

            <div class="panel colors">
              ${_t.map(t=>{const i=`color_${t.key}`,r=this._busy.has(i),o=a?.key===t.key;return I`<button
                  class="swatch ${o?"selected":""} ${r?"busy":""}"
                  style="background:${t.css}"
                  aria-disabled=${r?"true":"false"}
                  aria-label=${Ut(s,i)}
                  aria-pressed=${o?"true":"false"}
                  title=${Ut(s,i)}
                  @click=${()=>this._run(i,"light","turn_on",t.hs?{entity_id:e,hs_color:t.hs}:{entity_id:e,effect:"rainbow"})}
                ></button>`})}
            </div>

            <div class="panel row four">
              ${gt.map(e=>this._key(`transition_${e}`,{text:ft(e),pressed:l===e,disabled:!t.transition,run:()=>t.transition&&this._run(`transition_${e}`,"select","select_option",{entity_id:t.transition,option:e})}))}
            </div>

            <div class="row bottom ${this._config.show_time?"":"no-time"}">
              ${this._config.show_time?I`<div class="panel grid2">
                    ${this._button(t,"hour_plus",{text:`${Ut(s,"hour")} +`})}
                    ${this._button(t,"minute_plus",{text:`${Ut(s,"minute")} +`})}
                    ${this._button(t,"hour_minus",{text:`${Ut(s,"hour")} −`})}
                    ${this._button(t,"minute_minus",{text:`${Ut(s,"minute")} −`})}
                  </div>`:q}
              <div class="panel stack">
                ${this._button(t,"brighter",{icon:"mdi:brightness-7",label:Ut(s,"brighter")})}
                ${this._button(t,"darker",{icon:"mdi:brightness-5",label:Ut(s,"darker")})}
              </div>
              <div class="panel stack">
                ${this._key("ldr",{text:"LDR",label:Ut(s,"ldr"),pressed:d,disabled:!t.ldr,run:()=>t.ldr&&this._run("ldr","switch","toggle",{entity_id:t.ldr})})}
                ${this._button(t,"mode",{text:Ut(s,"mode"),label:Ut(s,"mode_hint")})}
              </div>
            </div>

            <div
              class="level"
              role="meter"
              aria-label=${Ut(s,"level")}
              aria-valuemin="0"
              aria-valuemax=${p}
              aria-valuenow=${u??0}
              title="${u??"?"}/${p}"
            >
              <div class="level-fill" style="transform:scaleX(${u?u/p:0})"></div>
            </div>
          </div>
          <p class="line error ${this._error?"shown":""}" role="status" aria-live="polite">${this._error?I`<ha-icon icon="mdi:alert-circle-outline"></ha-icon>${this._error}`:q}</p>
        </div>
      </ha-card>
    `}_renderSync(t,e,s,i,r,o,n){const a=I`<option value="">${Ut(this.hass,"unchanged")}</option>`;return I`
      <form class="sync" @submit=${async t=>{t.preventDefault();const e=new FormData(t.target),s={device_id:this._config.device_id,power:"on"===e.get("power"),ldr:"on"===e.get("ldr")};for(const t of["region","color","transition"]){const i=e.get(t);i&&(s[t]=i)}const i=Number(e.get("level"));i>=1&&(s.brightness_level=i),await this._run("sync",mt,"set_assumed_state",s)&&(this._syncOpen=!1)}}>
        <p class="muted">${Ut(this.hass,"sync_hint")}</p>
        <label class="check"><input type="checkbox" name="power" ?checked=${t} /> ${Ut(this.hass,"on")}</label>
        <label class="check"><input type="checkbox" name="ldr" ?checked=${r} /> ${Ut(this.hass,"ldr")}</label>
        <label class="field"
          >${Ut(this.hass,"region")}
          <select name="region">
            ${a}
            ${bt.map(t=>I`<option value=${t} ?selected=${t===o}>${vt(t)}</option>`)}
          </select>
        </label>
        <label class="field"
          >${Ut(this.hass,"color")}
          <select name="color">
            ${a}
            ${_t.map(t=>I`<option value=${t.key} ?selected=${t.key===e}>${Ut(this.hass,`color_${t.key}`)}</option>`)}
          </select>
        </label>
        <label class="field"
          >${Ut(this.hass,"transition")}
          <select name="transition">
            ${a}
            ${gt.map(t=>I`<option value=${t} ?selected=${t===i}>${ft(t)}</option>`)}
          </select>
        </label>
        <label class="field"
          >${Ut(this.hass,"level")}
          <input type="number" name="level" min="1" max=${n} .value=${s?String(s):""} />
        </label>
        <button
          type="submit"
          class="key text ${this._busy.has("sync")?"busy":""}"
          aria-disabled=${this._busy.has("sync")?"true":"false"}
        >
          ${Ut(this.hass,"save")}
        </button>
      </form>
    `}}Ot.properties={hass:{attribute:!1},_config:{state:!0},_syncOpen:{state:!0},_busy:{state:!0},_error:{state:!0}},Ot.styles=o`
    :host {
      --clt-accent: var(--primary-color);
      --clt-ease: cubic-bezier(0.16, 1, 0.3, 1);
      --clt-gap: 12px;
      --clt-key: 56px;
      --clt-hover: color-mix(in srgb, var(--primary-text-color) 6%, var(--card-background-color));
    }
    ha-card {
      padding: 16px 16px calc(16px + var(--clt-safe-bottom, 0px));
    }
    .card {
      container-type: inline-size;
    }
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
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
      display: grid;
      grid-template-columns: auto minmax(0, 1fr);
      grid-auto-flow: column;
      grid-auto-columns: auto;
      align-items: center;
      gap: 8px;
      margin-bottom: var(--clt-gap);
    }
    .name {
      font-weight: 500;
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
      margin: 0;
      color: var(--error-color);
    }
    .error.shown {
      margin-top: var(--clt-gap);
    }
    .body.disabled {
      opacity: 0.4;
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
    .key:disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }
    @media (hover: hover) {
      .key:not(.active):not(:disabled):not([aria-disabled="true"]):hover,
      .icon-btn:hover {
        background-color: var(--clt-hover);
      }
      .key.active:not([aria-disabled="true"]):hover,
      .swatch:not([aria-disabled="true"]):hover {
        opacity: 0.85;
      }
    }
    .key:not(:disabled):active,
    .swatch:active,
    .icon-btn:active {
      transform: scale(0.97);
    }
    [aria-disabled="true"] {
      cursor: progress;
    }
    .key:focus-visible,
    .swatch:focus-visible,
    .icon-btn:focus-visible {
      outline: 2px solid var(--clt-accent, var(--primary-color));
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
      min-width: 44px;
      min-height: 44px;
      margin: -8px -8px -8px 0;
      background-color: transparent;
      border-radius: 50%;
      color: var(--secondary-text-color);
      transition:
        transform 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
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
      .icon-btn,
      .level-fill {
        transition: none;
      }
      .key:not(:disabled):active,
      .swatch:active,
      .icon-btn:active {
        transform: none;
      }
      .busy {
        animation: none;
        opacity: 0.6;
      }
    }
  `;const Pt=["--primary-color","--accent-color","--primary-text-color","--secondary-text-color","--text-primary-color","--disabled-text-color","--primary-background-color","--secondary-background-color","--card-background-color","--ha-card-background","--ha-card-border-radius","--ha-card-box-shadow","--ha-card-border-color","--ha-card-border-width","--divider-color","--error-color","--success-color","--state-icon-color","--mdc-dialog-scrim-color","--ha-font-family-body"];function Rt(t,e){const s=getComputedStyle(t);for(const t of Pt){const i=s.getPropertyValue(t);i?e.style.setProperty(t,i):e.style.removeProperty(t)}}class Ht extends nt{constructor(){super(...arguments),this._downOnBackdrop=!1,this._finish=()=>{this.isConnected&&(this.remove(),this.dispatchEvent(new Event("closed")))},this._onCancel=t=>{t.preventDefault(),this.close()},this._onPointerDown=t=>{this._downOnBackdrop=this._isBackdrop(t.target)},this._onClick=t=>{const e=this._downOnBackdrop;this._downOnBackdrop=!1,e&&this._isBackdrop(t.target)&&this.close()}}close(){const t=this._dialog;t?.open&&t.close(),this._finish()}get _dialog(){return this.renderRoot.querySelector("dialog")}_isBackdrop(t){return t===this._dialog||t instanceof HTMLElement&&(t.classList.contains("sheet")||t.classList.contains("bar"))}firstUpdated(){const t=this._dialog;"function"==typeof t.showModal?t.showModal():t.setAttribute("open","")}updated(t){if(t.has("config")&&this.config){const t=this.renderRoot.querySelector("clt-wortuhr-remote-card");t?.setConfig({...this.config,type:"custom:clt-wortuhr-remote-card"})}}render(){const t=this.config?.name||(this.hass?kt(this.hass,this.config?.device_id):"");return I`
      <dialog
        aria-label=${t}
        @cancel=${this._onCancel}
        @close=${this._finish}
        @pointerdown=${this._onPointerDown}
        @click=${this._onClick}
      >
        <div class="sheet">
          <div class="bar">
            <button class="close" autofocus aria-label=${Ut(this.hass,"close")} @click=${()=>this.close()}>
              <ha-icon icon="mdi:close"></ha-icon>
            </button>
          </div>
          <clt-wortuhr-remote-card .hass=${this.hass}></clt-wortuhr-remote-card>
        </div>
      </dialog>
    `}}Ht.properties={hass:{attribute:!1},config:{attribute:!1}},Ht.styles=o`
    :host {
      display: contents;
      --clt-ease: cubic-bezier(0.16, 1, 0.3, 1);
    }
    dialog {
      width: min(440px, calc(100vw - 32px));
      max-width: none;
      max-height: calc(100dvh - 32px);
      padding: 0;
      border: none;
      background: transparent;
      color: var(--primary-text-color);
      font-family: var(--ha-font-family-body, inherit);
      overflow: auto;
      overscroll-behavior: contain;
    }
    dialog::backdrop {
      background: var(--mdc-dialog-scrim-color, rgb(16 16 20 / 0.5));
    }
    .sheet {
      display: grid;
      gap: 8px;
      animation: clt-rise 200ms var(--clt-ease);
    }
    .bar {
      display: grid;
      justify-content: end;
    }
    .close {
      display: grid;
      place-items: center;
      width: 44px;
      height: 44px;
      border: none;
      border-radius: 50%;
      background-color: var(--card-background-color);
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px var(--divider-color);
      cursor: pointer;
      transition:
        transform 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    @media (hover: hover) {
      .close:hover {
        background-color: color-mix(in srgb, var(--primary-text-color) 6%, var(--card-background-color));
      }
    }
    .close:active {
      transform: scale(0.97);
    }
    .close:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
    @keyframes clt-rise {
      from {
        transform: translateY(16px);
        opacity: 0;
      }
    }
    @media (max-width: 600px) {
      dialog {
        width: 100vw;
        max-height: 90dvh;
        margin: auto 0 0;
      }
      .bar {
        padding: 0 8px;
      }
      clt-wortuhr-remote-card {
        --ha-card-border-radius: 16px 16px 0 0;
        --clt-safe-bottom: env(safe-area-inset-bottom, 0px);
      }
      @keyframes clt-rise {
        from {
          transform: translateY(32px);
          opacity: 0;
        }
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .sheet {
        animation: none;
      }
      .close {
        transition: none;
      }
      .close:active {
        transform: none;
      }
    }
  `;class Mt extends nt{constructor(){super(...arguments),this.preview=!1,this._busy=!1,this._errorTexts=new Ct,this._lookup=new yt}get hass(){return this._hass}set hass(t){const e=this._hass;this._hass=t,this._dialog&&(this._dialog.hass=t),this.requestUpdate("hass",e)}static getConfigElement(){return document.createElement("clt-wortuhr-card-editor")}static getStubConfig(t){const e=xt(t);return e?{device_id:e}:{}}setConfig(t){if(!t||"object"!=typeof t)throw new Error("Invalid configuration");if(void 0!==t.device_id&&"string"!=typeof t.device_id)throw new Error("device_id must be a string");if(void 0!==t.name&&"string"!=typeof t.name)throw new Error("name must be a string");if(void 0!==t.show_time&&"boolean"!=typeof t.show_time)throw new Error("show_time must be true or false");this._config={show_time:!0,...t},this._dialog&&(this._dialog.config=this._config)}getCardSize(){return 1}getGridOptions(){return{columns:6,min_columns:6,rows:1,min_rows:1}}disconnectedCallback(){window.clearTimeout(this._errorTimer),this._error=void 0,super.disconnectedCallback(),queueMicrotask(()=>{this.isConnected||(this._dialog?.close(),this._dialog=void 0)})}shouldUpdate(t){if(!t.has("hass")||t.size>1)return!0;if(!this._hass)return!0;const e=this._lookup.get(this._hass,this._config?.device_id).light;return wt(t.get("hass"),this._hass,[e])}updated(t){const e=t.get("hass");this._dialog&&t.has("hass")&&e?.themes!==this._hass?.themes&&Rt(this,this._dialog)}_open(){if(this._dialog||!this._config||this.preview)return;const t=document.createElement("clt-wortuhr-dialog");Rt(this,t),t.hass=this._hass,t.config=this._config,t.addEventListener("closed",()=>{this._dialog=void 0,this.isConnected&&this.renderRoot.querySelector("button.open")?.focus()}),this._dialog=t,document.body.appendChild(t)}async _toggle(t,e){if(this._hass&&!this._busy){this._busy=!0;try{await this._hass.callService("light",e?"turn_off":"turn_on",{entity_id:t},void 0,!1)}catch(t){this._error=await this._errorTexts.text(this._hass,t),window.clearTimeout(this._errorTimer),this._errorTimer=window.setTimeout(()=>this._error=void 0,6e3)}finally{this._busy=!1}}}_empty(t){return I`<ha-card>
      <div class="tile empty">
        <span class="icon"><ha-icon icon="mdi:clock-digital"></ha-icon></span>
        <span class="secondary">${t}</span>
      </div>
    </ha-card>`}render(){const t=this._hass;if(!t||!this._config)return q;if(!this._config.device_id)return this._empty(Ut(t,"choose_device"));const e=this._lookup.get(t,this._config.device_id).light;if(!e)return this._empty(Ut(t,"no_entities"));const s=t.states[e],i=St(s),r="on"===s?.state,o=Et(At(s)),n=s?.attributes.brightness_level,a=s?.attributes.brightness_steps??10,c=i&&!!s?.attributes.assumed_state,l=this._config.name||kt(t,this._config.device_id),d=c?`${Ut(t,"power")} (${Ut(t,"assumed_state")})`:Ut(t,"power"),h=i?[Ut(t,r?"on":"off"),n?`${n}/${a}`:"",c?Ut(t,"assumed"):""].filter(Boolean).join(" · "):Ut(t,"unavailable");return I`
      <ha-card>
        <div class="tile" style=${o?`--clt-accent:${o}`:""}>
          <button
            class="open"
            aria-haspopup="dialog"
            aria-label="${l}: ${Ut(t,"open_remote")}"
            @click=${this._open}
          >
            <span class="icon ${r&&i?"on":""}"><ha-icon icon="mdi:clock-digital"></ha-icon></span>
            <span class="text">
              <span class="primary">${l}</span>
              <span class="secondary ${this._error?"error":""}">${this._error??h}</span>
            </span>
          </button>
          <button
            class="power ${r?"on":""} ${this._busy?"busy":""}"
            ?disabled=${!i}
            aria-disabled=${this._busy?"true":"false"}
            aria-label=${d}
            title=${d}
            aria-pressed=${r?"true":"false"}
            @click=${()=>this._toggle(e,r)}
          >
            <ha-icon icon="mdi:power"></ha-icon>
          </button>
          <span class="sr-only" role="status" aria-live="polite">${this._error??""}</span>
        </div>
      </ha-card>
    `}}Mt.properties={hass:{attribute:!1,noAccessor:!0},preview:{type:Boolean},_config:{state:!0},_busy:{state:!0},_error:{state:!0}},Mt.styles=o`
    :host {
      --clt-accent: var(--primary-color);
      --clt-ease: cubic-bezier(0.16, 1, 0.3, 1);
      --clt-hover: color-mix(in srgb, var(--primary-text-color) 6%, var(--card-background-color));
    }
    ha-card {
      height: 100%;
      overflow: hidden;
    }
    .tile {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      align-items: center;
      gap: 8px;
      height: 100%;
      padding: 0 8px 0 0;
      box-sizing: border-box;
    }
    .tile.empty {
      grid-template-columns: auto minmax(0, 1fr);
      gap: 12px;
      padding: 8px 12px;
    }
    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
    }
    button {
      font: inherit;
      color: inherit;
      border: none;
      cursor: pointer;
    }
    .open {
      display: grid;
      grid-template-columns: auto minmax(0, 1fr);
      align-items: center;
      gap: 12px;
      height: 100%;
      padding: 8px 0 8px 12px;
      background-color: transparent;
      text-align: start;
      border-radius: var(--ha-card-border-radius, 12px);
      transition:
        transform 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .icon {
      display: grid;
      place-items: center;
      width: 40px;
      height: 40px;
      border-radius: 50%;
      background-color: var(--secondary-background-color);
      color: var(--state-icon-color);
      transition: background-color 200ms var(--clt-ease);
    }
    .icon.on {
      background-color: color-mix(in srgb, var(--clt-accent) 28%, var(--card-background-color));
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--clt-accent) 60%, transparent);
    }
    .text {
      display: grid;
      min-width: 0;
    }
    .primary,
    .secondary {
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .primary {
      font-weight: 500;
      color: var(--primary-text-color);
    }
    .secondary {
      font-size: 0.85em;
      color: var(--secondary-text-color);
    }
    .secondary.error {
      color: var(--error-color);
    }
    .power {
      display: grid;
      place-items: center;
      width: 44px;
      height: 44px;
      border-radius: 50%;
      background-color: var(--secondary-background-color);
      color: var(--secondary-text-color);
      transition:
        transform 200ms var(--clt-ease),
        opacity 200ms var(--clt-ease),
        background-color 200ms var(--clt-ease);
    }
    .power.on {
      background-color: color-mix(in srgb, var(--clt-accent) 28%, var(--card-background-color));
      color: var(--primary-text-color);
      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--clt-accent) 60%, transparent);
    }
    .power:disabled {
      opacity: 0.4;
      cursor: not-allowed;
    }
    .power[aria-disabled="true"] {
      cursor: progress;
    }
    @media (hover: hover) {
      .open:hover {
        background-color: var(--clt-hover);
      }
      .power:not(:disabled):not([aria-disabled="true"]):hover {
        opacity: 0.85;
      }
    }
    .open:active,
    .power:not(:disabled):active {
      transform: scale(0.97);
    }
    .open:focus-visible,
    .power:focus-visible {
      outline: 2px solid var(--clt-accent, var(--primary-color));
      outline-offset: -2px;
    }
    .busy {
      animation: clt-busy 800ms ease-in-out infinite;
    }
    @keyframes clt-busy {
      50% {
        opacity: 0.45;
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .open,
      .icon,
      .power {
        transition: none;
      }
      .open:active,
      .power:not(:disabled):active {
        transform: none;
      }
      .busy {
        animation: none;
        opacity: 0.6;
      }
    }
  `;const zt=["device_id","name"],Nt=[{name:"device_id",required:!0,selector:{device:{filter:{integration:mt}}}},{name:"name",selector:{text:{}}}],Lt=[...Nt,{name:"show_time",selector:{boolean:{}}}];class Dt extends nt{constructor(){super(...arguments),this._label=t=>Ut(this.hass,"device_id"===t.name?"device":t.name),this._helper=t=>"name"===t.name?Ut(this.hass,"name_helper"):void 0}setConfig(t){this._config={...t}}get _isRemote(){return!!this._config?.type?.includes("remote")}_changed(t){t.stopPropagation();const e=t.detail?.value;if(!e||"object"!=typeof e)return;const s={...e};for(const t of zt){const e=s[t];(null==e||"string"==typeof e&&""===e.trim())&&delete s[t]}this._config?.type&&(s.type=this._config.type),this._config=s,this.dispatchEvent(new CustomEvent("config-changed",{detail:{config:s},bubbles:!0,composed:!0}))}render(){if(!this.hass||!this._config)return q;const t=this._isRemote?{show_time:!0,...this._config}:this._config;return I`<ha-form
      .hass=${this.hass}
      .data=${t}
      .schema=${this._isRemote?Lt:Nt}
      .computeLabel=${this._label}
      .computeHelper=${this._helper}
      @value-changed=${this._changed}
    ></ha-form>`}}function Bt(t,e){customElements.get(t)||customElements.define(t,e)}function jt(t){window.customCards=window.customCards||[],window.customCards.some(e=>e.type===t.type)||window.customCards.push(t)}Dt.properties={hass:{attribute:!1},_config:{state:!0}},Bt("clt-wortuhr-remote-card",Ot),jt({type:"clt-wortuhr-remote-card",name:"CLT Wortuhr Remote",description:"All keys of the CLT remote with state display.",preview:!0}),Bt("clt-wortuhr-card-editor",Dt),Bt("clt-wortuhr-dialog",Ht),Bt("clt-wortuhr-tile-card",Mt),jt({type:"clt-wortuhr-tile-card",name:"CLT Wortuhr Tile",description:"Compact tile with power key. Tap to open the remote.",preview:!0}),console.info("%c CLT-WORTUHR-CARDS %c 0.1.0 ","background:#3949ab;color:#fff","");
