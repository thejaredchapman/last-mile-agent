import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import {messages} from "./messages";

type Language = "en" | "es" | "fr";
const LanguageContext = createContext<{
 language: Language;
 setLanguage: (language:Language)=>void;
 tr: (text:string)=>string;
} | null>(null);

export function LanguageProvider({children}:{children:ReactNode}) {
 const [language,setLanguage]=useState<Language>(()=> {
  const saved=localStorage.getItem("portal-language");
  return saved==="es"||saved==="fr"?saved:"en";
 });
 useEffect(()=>{
  document.documentElement.lang=language;
  localStorage.setItem("portal-language",language);
 },[language]);
 function tr(text:string){
   if(language==="en") return text;
   return messages[text]?.[language] ?? text;
 }
 return <LanguageContext.Provider value={{language,setLanguage,tr}}>{children}</LanguageContext.Provider>;
}

export function useLanguage(){
 const value=useContext(LanguageContext);
 if(!value) throw Error("LanguageProvider is missing");
 return value;
}

const languages={en:"English",es:"Español",fr:"Français"} as const;
export function LanguagePicker(){
 const {language,setLanguage,tr}=useLanguage();
 const order=Object.keys(languages) as Language[];
 const next=order[(order.indexOf(language)+1)%order.length];
 return <div className="language">
 <button type="button" lang={language} aria-label={tr("Language")+" · "+languages[language]+" → "+languages[next]} title={languages[next]} onClick={()=>setLanguage(next)}>
 <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><circle cx="12" cy="12" r="10"/><ellipse cx="12" cy="12" rx="4.5" ry="10"/><path d="M2 12h20"/></svg>
 {languages[language]}
 </button>
 </div>
}
