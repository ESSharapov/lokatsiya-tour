import {createContext,useContext} from 'react';
import {RotateCcw} from 'lucide-react';
export const ResetContext=createContext<()=>void>(()=>{});
export function ResetFilters(){const reset=useContext(ResetContext);return <button type="button" className="reset-filters" onClick={reset}><RotateCcw size={17}/>Сбросить фильтры</button>}
