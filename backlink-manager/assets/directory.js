'use strict';
const $ = id => document.getElementById(id);
const make = (tag,text='',className='') => {
  const el=document.createElement(tag); el.textContent=text; el.className=className; return el;
};
function button(label,click,style=''){
  const el=make('button',label,style); el.type='button'; el.onclick=click; return el;
}
function anchor(label,url){
  if(!/^https?:\/\//i.test(url||''))return make('span',label);
  const a=make('a',label);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a;
}
function badge(value){
  const style=['高','免费','无需','免费普通直链','有免费档','已核验'].includes(value)?'good':['低','必须','需付费','排除','暂停','失效'].includes(value)?'bad':['需人工','人机验证','本人操作','访问受阻','部分核验'].includes(value)?'warn':'';
  return make('span',value||'未知','badge '+style);
}
function setOptions(el,list,prompt=''){
  el.replaceChildren(); if(prompt) el.add(new Option(prompt,''));
  for(const item of list) el.add(Array.isArray(item)? new Option(item[1],item[0]):new Option(item,item));
}
function message(text){
  if($('drawer').open){$('feedback').textContent=text;return}
  $('notice').textContent=text;$('notice').hidden=false;clearTimeout(message.timer);
  message.timer=setTimeout(()=>$('notice').hidden=true,4500);
}
async function api(path,method='GET',data){
  const opts={method,headers:{'X-Channel-Client':'local'}};
  if(data){opts.headers['Content-Type']='application/json';opts.body=JSON.stringify(data)}
  const res=await fetch('/api/'+path,opts);const payload=await res.json();
  if(payload.code!=='000000')throw new Error(payload.message);
  return payload.data;
}
window.addEventListener('unhandledrejection',e=>message(e.reason.message||'无法连接本地服务'));
let config, preset='all',offset=0,revision=0,active,results;
const limit=20;
const searchFields=['kind','quality','price','reciprocal','verification','login','automation','form','link_policy','stage','review','email'];
function params(){
  const p=new URLSearchParams({preset,offset,limit,sort:$('sort').value});
  for(const key of ['project','q',...searchFields]){
    const v=$(key).value.trim();if(v)p.set(key,v);
  }
  if($('unused').checked&&$('project').value)p.set('unused','1');
  if($('auto').checked)p.set('auto','1');
  return p;
}
function renderMenu(){
  $('views').replaceChildren();
  for(const [key,label] of Object.entries(config.presets)){
    const el=button(label,()=>{preset=key;renderMenu();reset();},preset===key?'active':'');
    el.append(make('small',config.counts[key].toLocaleString()));$('views').append(el);
  }
}
async function load(){
  const n=++revision;
  const data=await api('channels?'+params());
  if(n!==revision)return;
  results=data;
  $('title').textContent=config.presets[preset];
  $('count').textContent='共 '+data.matched.toLocaleString()+' 家';
  $('rows').replaceChildren(...data.records.map(renderRow));
  $('empty').hidden=data.records.length>0;
  $('prev').disabled=!offset;$('next').disabled=offset+limit>=data.matched;
  $('page').textContent=data.matched?(offset+1)+' – '+(offset+data.records.length)+' / '+data.matched.toLocaleString():'0 / 0';
  $('export').disabled=!data.matched;
}
function dual(value,description){
  const c=make('td');c.append(value,make('small',description||''));return c;
}
function renderRow(r){
  const tr=make('tr');tr.dataset.id=r.id;
  const state=r.project_status==='shared'?'共用入口已处理':config.states[r.project_status]||'';
  const counts=r.projects?(r.live+' 已上线 · '+r.pending+' 待核'):'尚无记录';
  const name=dual(make('strong',r.name),r.kind+' · '+r.domain);
  const detail=make('td');detail.append(button('查看 ›',e=>{e.stopPropagation();openItem(r.id)}));
  tr.append(name,dual(badge(r.quality),r.strict?'符合三项':''),
    dual(badge(r.price),'反链 '+r.reciprocal),dual(make('span',r.verification==='未知'?'验证待查':r.verification==='无需'?'无需验证':r.verification),r.automation),
    dual(make('span',r.checked||'—'),r.stage),dual(make('span',state||counts),r.last_at?.slice(0,10)||''),detail);
  tr.onclick=()=>openItem(r.id);return tr;
}
function reset(){offset=0;return load()}
function clearFilters(){
  for(const k of searchFields){$(k).value='';$(k).classList.remove('chosen')}
  $('q').value='';$('auto').checked=false;$('unused').checked=false;$('sort').value='priority';reset();
}
async function refresh({site}={}){
  config=await api('filters');
  $('summary').textContent='收录 '+config.counts.all.toLocaleString()+' 家网站，'+config.counts.free+' 家可选免费入口，'+config.counts.strict+' 家符合免费、普通直链和表单三项条件';
  renderMenu();
  const previous=site||$('project').value;
  setOptions($('project'),config.projects.map(x=>[x.site,x.name+' · '+x.site]),'全部项目');
  $('project').value=previous;$('unused').disabled=!previous;
  for(const key of searchFields){
    let el=$(key);const val=el?.value||'';
    if(!el){
      el=make('select');el.id=key;el.setAttribute('aria-label',config.labels[key]);
      el.onchange=()=>{el.classList.toggle('chosen',!!el.value);reset()};$('filters').append(el);
    }
    setOptions(el,key==='kind'?config.kinds:config.choices[key],config.labels[key]);
    el.value=val;
  }
  if(!$('clear')){const el=button('清空条件',clearFilters);el.id='clear';$('filters').append(el)}
  await load();
}
function row(label,value){
  const el=make('div','','row'),body=make('div');
  body.append(value instanceof Node?value:document.createTextNode(value||'待核实'));
  el.append(make('span',label),body);return el;
}
function present(item,view){
  active=item;
  $('caption').textContent=item?item.name:'发现新站';
  $('subtitle').textContent=item?item.domain+'  ·  '+item.id+'  ·  版本 '+item.version:'先登记线索，再核验规则';
  const sheet=$('sheet');sheet.replaceChildren();$('feedback').textContent='';
  if(item){
    const tabs=make('div','','switch');
    for(const [key,label] of [['read','详情'],['edit','核验更新'],['outcome','记投稿'],['history','历史记录']]){
      tabs.append(button(label,()=>present(item,key),key===view?'active':''));
    }
    sheet.append(tabs);
  }
  if(view==='read')readView(sheet,item);
  else if(view==='history')historyView(sheet,item);
  else formView(sheet,item,view);
  if(!$('drawer').open)$('drawer').showModal();
  $('drawer').scrollTop=0;
}
async function openItem(id){present(await api('channels/'+encodeURIComponent(id)),'read')}
function readView(sheet,r){
  const info=r.strict?'符合三条件。投递前核对产品适用范围及是否允许代理。':!r.eligible?'暂不加入免费投递队列。':r.auto?'支持自动提交，投递前仍需确认资格和项目资料。':'可申请免费收录。自动化条件需单独确认。';
  sheet.append(make('p',info,'memo'),row('投稿入口',anchor(r.url,r.url)),row('类型',r.kind+(r.provisional?' · 名称待核实':'')),row('核验状态',r.stage+' · '+(r.checked||'未核验')));
  for(const k of ['portal','portal_url','board','fit','requirements','notes','tags'])if(r[k])sheet.append(row(config.labels[k],k==='portal_url'?anchor(r[k],r[k]):r[k]));
  sheet.append(make('h3','费用与限制'));
  for(const k of ['price','fee_detail','reciprocal','verification','login','email','automation','form','access','review','wait'])if(r[k])sheet.append(row(config.labels[k],r[k]));
  sheet.append(make('h3','质量与证据'),row('质量初评',badge(r.quality)),row('评级依据',r.quality_reason),row('优先分',r.score+' · '+(r.reasons.join('、')||'证据不足')),row('免费档链接',r.link_policy),row('链接说明',r.link));
  for(const k of ['source','sample'])if(r[k])sheet.append(row(config.labels[k],anchor(r[k],r[k])));
  if(r.sample)sheet.append(row('样本属性',[r.observed,r.target,r.sample_checked].filter(Boolean).join(' · ')));
  sheet.append(make('h3','项目经验'),row('当前实绩',r.live+' 已上线，'+r.pending+' 待核，'+r.failed+' 失败或受阻，'+r.lost+' 已失效'));
  if(r.last_at)sheet.append(row('最近记录',config.states[r.last_status]+' · '+r.last_note));
  if(r.last_page)sheet.append(row('上次核实',anchor(r.last_page,r.last_page)),row('实投属性',r.last_rel));
  sheet.append(make('h3','线索来源'));
  for(const s of r.origins||[])sheet.append(row('来源',anchor(s,s)));
  for(const u of r.aliases||[])sheet.append(row('其他地址',anchor(u,u)));
  for(const e of r.evidence||[])sheet.append(row('历史线索',e));
}
function historyView(sheet,r){
  sheet.append(make('h3','项目投稿'));
  if(!r.history.length)sheet.append(make('p','没有投稿记录。','muted'));
  for(const h of r.history){
    const el=make('div','','entry');
    el.append(make('b',config.states[h.status]+' · '+h.site),make('small',h.at,'muted'),make('p',h.note));
    if(h.page)el.append(row('公开页',anchor(h.page,h.page)),row('目标',h.target),row('链接属性',h.rel));
    if(h.due)el.append(row('下次复查',h.due));
    sheet.append(el);
  }
  sheet.append(make('h3','平台修订'));
  if(!r.revisions.length)sheet.append(make('p','当前为初始资料，尚未修改。','muted'));
  for(const v of r.revisions){
    const el=make('div','','entry');el.append(make('b',v.action),make('small',v.at,'muted'));
    for(const [k,pair] of Object.entries(v.changes)){
      if(config.labels[k])el.append(row(config.labels[k],pair.map(x=>x||'—').join(' → ')));
    }
    sheet.append(el);
  }
}
const editKeys=['name','kind','url','stage','price','fee_detail','reciprocal','login','verification','email','review','wait','automation','form','link_policy','quality','quality_reason','source','sample','target','observed','sample_checked','fit','requirements','notes','tags','portal','portal_url'];
const fieldNames={origin:'发现来源',project:'所属项目',status:'处理结果',note:'这次的具体经验',page:'公开结果页',target_url:'实际指向网址',rel:'实投链接属性',due:'下次复查',scheduled:'排期日期'};
function field(key,value,required=false){
  const group=key==='project'?config.projects.map(x=>[x.site,x.name+' · '+x.site]):
    key==='status'?Object.entries(config.states).filter(x=>!['active','ready'].includes(x[0])):config.choices[key];
  const label=make('label',(fieldNames[key]||config.labels[key])+(required?' *':''));
  const area=['notes','note','quality_reason','fit','requirements'].includes(key);
  const el=make(group?'select':area?'textarea':'input');
  if(area||['url','origin','source','sample','page','target_url','portal_url','tags'].includes(key))label.className='wide';
  if(group)setOptions(el,group,['status','project'].includes(key)?'请选择':'');
  if(['sample_checked','due','scheduled'].includes(key))el.type='date';
  el.name=key;el.required=required;el.value=value||'';label.append(el);return label;
}
function newProject(item=null){
  const drawer=$('drawer'),form=make('form'),grid=make('div','','grid');
  $('caption').textContent='新建项目';
  $('subtitle').textContent='为需要推广的网站建立独立的投稿记录';
  $('feedback').textContent='';
  function input(name,label,placeholder,limit,required=false){
    const el=make('input'),wrapper=make('label',label,'wide');
    el.name=name;el.placeholder=placeholder;el.required=required;el.maxLength=limit;
    el.autocomplete='off';wrapper.append(el);grid.append(wrapper);return el;
  }
  const url=input('url','网站地址 *','https://example.com/',2048,true);
  url.inputMode='url';
  input('name','项目名称','留空时使用域名',120);
  const alias=input('key','同域项目别名（选填）','同一域名有多个产品时填写',64);
  alias.pattern='[a-z0-9][a-z0-9\\-]{0,63}';
  alias.title='使用小写字母、数字或连字符，以字母或数字开头';
  const controls=make('div','','buttons'),submit=make('button','创建项目','primary');
  submit.type='submit';
  controls.append(button('取消',()=>item?present(item,'outcome'):drawer.close()),submit);
  form.append(make('p','建档后即可登记投稿结果。已有项目会自动选中，原资料和进度保持不变。','memo'),grid,controls);
  $('sheet').replaceChildren(form);
  if(!drawer.open)drawer.showModal();
  drawer.scrollTop=0;url.focus();
  form.onsubmit=async event=>{
    event.preventDefault();submit.disabled=true;$('feedback').textContent='';
    const body=Object.fromEntries([...new FormData(form)].map(([k,v])=>[k,v.trim()]).filter(([,v])=>v));
    try{
      const saved=await api('projects','POST',body);
      offset=0;$('unused').checked=false;await refresh(saved);
      if(!form.isConnected||!drawer.open)return;
      if(item)present(item,'outcome');else drawer.close();
      message((saved.created?'已创建项目 · ':'已选中已有项目 · ')+saved.name);
    }catch(err){message(err.message);submit.disabled=false}
  };
}
function formView(sheet,r,view){
  if(view==='outcome'&&!config.projects.length){
    sheet.append(make('p','先为需要推广的网站建档，创建后将返回这里继续登记。','memo'),
      button('新建项目',()=>newProject(r),'primary'));return;
  }
  const form=make('form'),grid=make('div','','grid'),buttons=make('div','','buttons');
  const keys=view==='add'?['url','name','kind','origin','tags','notes']:view==='edit'?editKeys:['project','status','note','page','target_url','rel','due','scheduled'];
  const needs=view==='edit'?['name','kind','url']:view==='add'?['url','origin']:['project','status','note'];
  form.append(make('p',view==='edit'?'每次保存写入核验日期与修改历史。来源填官方规则页。未知条件请保留未知。':view==='add'?'重合域名会并入已有记录，不会覆盖已核验的规则。':'只写本地记录。标记已查到外链时，填写实际公开页和指向网址。','memo'));
  for(const key of keys)grid.append(field(key,key==='project'?$('project').value:view==='edit'?r[key]:'',needs.includes(key)));
  form.append(grid);
  if(view==='outcome'){
    const extra=make('details'),changed=make('div','','grid');
    extra.append(make('summary','同时修订平台规则（仅填写新发现）'));
    for(const key of ['price','reciprocal','verification','automation','wait','source','notes']){
      const label=field(key,r[key]); const input=label.querySelector('input,select,textarea');
      input.name='fact_'+key;changed.append(label);
    }
    extra.append(changed);form.append(extra);
  }
  const submit=make('button',view==='add'?'登记网站':view==='edit'?'保存核验':'记录结果','primary');
  submit.type="submit";buttons.append(button('取消',()=>r?present(r,'read'):$('drawer').close()),submit);
  form.append(buttons);sheet.append(form);
  form.onsubmit=async e=>{
    e.preventDefault();submit.disabled=true;
    const body=Object.fromEntries(new FormData(form));
    for(const k of Object.keys(body)){
      if(view==='edit'?body[k]===(r[k]||''):!body[k])delete body[k];
    }
    let route='channels',method='POST';
    if(view==='edit'){
      method='PATCH';route+='/'+r.id;
      body.version=r.version;body.checked=new Date().toLocaleDateString('sv-SE');
    }else if(view==='outcome'){
      route+='/'+r.id+'/outcomes';
      const facts={};
      for(const k of Object.keys(body)){
        if(!k.startsWith('fact_'))continue;
        const field=k.slice(5);
        if(body[k]!==r[field])facts[field]=body[k];
        delete body[k];
      }
      if(Object.keys(facts).length){body.facts=facts;body.version=r.version}
      if(body.target_url){body.target=body.target_url;delete body.target_url}
    }
    try{
      const saved=await api(route,method,body);
      await refresh();await openItem(saved.id||r.id);
      $('subtitle').textContent+='  ·  已保存';
    }catch(err){message(err.message);submit.disabled=false}
  };
}
$('prev').onclick=()=>{offset=Math.max(0,offset-limit);load()};
$('next').onclick=()=>{offset+=limit;load()};
$('sort').onchange=reset;
$('project').onchange=()=>{
  $('unused').disabled=!$('project').value;
  $('unused').checked=!$('unused').disabled;reset();
};
$('auto').onchange=reset;$('unused').onchange=reset;$('refresh').onclick=refresh;
$('new-project').onclick=()=>newProject();
$('q').oninput=()=>{clearTimeout(load.timer);load.timer=setTimeout(reset,220)};
$('add').onclick=()=>present(null,'add');$('close').onclick=()=>$('drawer').close();
$('export').onclick=async()=>{
  $('export').disabled=true;
  try{
    const p=params();p.delete('offset');p.delete('limit');
    const data=await api('channels/export?'+p);
    const uri=URL.createObjectURL(new Blob([data.csv],{type:'text/csv;charset=utf-8'}));
    const link=make('a');link.href=uri;link.download='外链筛选结果.csv';link.click();setTimeout(()=>URL.revokeObjectURL(uri),1500);
  }finally{$('export').disabled=false}
};
refresh();
