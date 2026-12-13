export function capitalCents(text){
 if(!/^(?:0|[1-9]\d{0,5})(?:\.\d{1,2})?$/.test(text))throw Error('Use whole USD or at most two decimal places; no rounding');
 const [whole,fraction='']=text.split('.');const cents=Number(whole)*100+Number(fraction.padEnd(2,'0'));
 if(cents<100||cents>10000000)throw Error('Fictional capital must be $1–$100,000');
 return cents;
}
