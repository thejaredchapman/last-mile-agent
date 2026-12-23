import {useState} from "react";
import {useLanguage} from "./language";
import { Icon } from "./Icons";

const week = [
  ["Sunny", 72, 48, "sun"],
  ["Storms", 84, 39, "storm"],
  ["Snow", 28, 9, "snow"],
  ["Deep freeze", 6, -14, "snow"],
  ["Heavy rain", 54, 37, "rain"],
  ["High winds", 68, 42, "wind"],
  ["Heat wave", 101, 76, "sun"],
] as const;

export function Weather({ today }: { today: Date }) {
  const {tr,language}=useLanguage();
  const [unit,setUnit]=useState(()=>localStorage.getItem("forecast-unit")==="C"?"C":"F");
  const format=new Intl.NumberFormat(language,{style:"unit",unit:unit==="C"?"celsius":"fahrenheit",unitDisplay:"long"});
  const temperature=(degrees:number)=>unit==="C"?Math.round((degrees-32)*5/9):degrees;
  return (
    <section className="panel forecast" aria-label={tr("Fictional seven-day forecast")}>
      <div className="between">
        <div><h2>{tr("7-day weather")}</h2><small>{tr("Fictional forecast")}</small></div>
        <div className="segments" role="group" aria-label={tr("Temperature unit")}>
          {["F","C"].map(value=><button type="button" key={value} aria-pressed={unit===value} onClick={()=>{setUnit(value);localStorage.setItem("forecast-unit",value)}}>°{value}</button>)}
        </div>
      </div>
      <ol>
        {week.map(([label, max, min, icon], index) => {
          const high=temperature(max),low=temperature(min); const day = new Date(today);
          day.setDate(day.getDate() + index);
          return (
            <li key={label} className={icon}>
              <strong>
                {index ? day.toLocaleDateString(language, { weekday: "short" }) : tr("Today")}
              </strong>
              <Icon name={icon} size={27} />
              <span>{tr(label)}</span>
              <div>
                <b aria-label={tr("High")+" "+format.format(high)}>{high}°</b>{" "}
                <span aria-label={tr("Low")+" "+format.format(low)}>{low}°</span>
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
