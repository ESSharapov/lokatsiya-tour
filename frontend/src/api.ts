export async function api<T>(url:string,options:RequestInit={}):Promise<T>{
 const r=await fetch('/api'+url,{credentials:'same-origin',headers:{'Content-Type':'application/json',...(options.headers||{})},...options});
 if(!r.ok){let msg='Ошибка запроса';try{const x=await r.json();msg=typeof x.detail==='string'?x.detail:msg}catch{}throw new Error(msg)}
 return r.json() as Promise<T>;
}
