export type User={id:number,email:string,role:string,role_name:string};
export type NavItem={id:string,title:string,icon:string};
export type Choice={id:number,name:string,city_id?:number,category_id?:number};
export type FilterChoices={cities:Choice[],objects:Choice[],platforms:Choice[]};
export type TouristObject={object_id:number,object_name:string,city_id:number,city_name:string,category_id:number,category_name:string,latitude:number,longitude:number,rating:number,rating_count:number};
export type Overview={kpi:{objects:number,ratings:number,reviews:number,avg_rating:number|null},objects:TouristObject[],categories:{name:string,count:number,share:number}[],top:TouristObject[],applied_filters:Record<string,string|number|null>};
export type FilterState={city_id:string,object_id:string,date_from:string,date_to:string,platform_id:string};
export const emptyFilter:FilterState={city_id:'',object_id:'',date_from:'',date_to:'',platform_id:''};
export function queryString(f:FilterState){const p=new URLSearchParams();Object.entries(f).forEach(([k,v])=>{if(v)p.set(k,v)});return p.toString()}
export const CATEGORY_COLORS:Record<string,string>={
 'Природные объекты':'#168A5B','Культурные объекты':'#E65345','Архитектурные объекты':'#2878D0',
 'Развлекательные объекты':'#F3A51C','Религиозные объекты':'#8456C7','Научные объекты':'#16A6B6'
};
