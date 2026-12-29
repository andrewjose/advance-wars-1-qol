// Headless GBA runner on libmgba. gbarun ROM SCRIPT
// flags.h MUST come before the other mGBA headers: it defines USE_DEBUGGERS etc. exactly as the installed library was built.
// Without it struct mCore has a different layout and savedataClone/savedataRestore call the wrong functions.
#if defined(__has_include)
# if __has_include(<mgba/flags.h>)
#  include <mgba/flags.h>
# endif
#endif
#include <mgba/core/core.h>
#include <mgba/core/config.h>
#include <mgba/core/log.h>
#include <mgba/core/serialize.h>
#include <mgba/internal/arm/arm.h>
#include <mgba/internal/gba/gba.h>
#include <mgba-util/vfs.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <fcntl.h>
static void nolog(struct mLogger*l,int c,enum mLogLevel v,const char*f,va_list a){(void)l;(void)c;(void)v;(void)f;(void)a;}
static struct mLogger lg={.log=nolog};
static struct mCore*c;static color_t*vb;static unsigned W,H;static long fr=0;
static unsigned keys(char*s){static const char*n[]={"A","B","SELECT","START","RIGHT","LEFT","UP","DOWN","R","L"};unsigned m=0;char b[128];snprintf(b,128,"%s",s);for(char*t=strtok(b,"+");t;t=strtok(0,"+")){int ok=0;for(int i=0;i<10;i++)if(!strcmp(t,n[i])){m|=1u<<i;ok=1;}if(!ok&&strcmp(t,"NONE")){fprintf(stderr,"bad key %s\n",t);exit(2);}}return m;}
static void run(unsigned k,int n){for(int i=0;i<n;i++){c->setKeys(c,k);c->runFrame(c);fr++;}}
static void shot(const char*f){FILE*o=fopen(f,"wb");if(!o){fprintf(stderr,"cannot write %s\n",f);exit(6);}fprintf(o,"P6\n%u %u\n255\n",W,H);for(unsigned i=0;i<W*H;i++){unsigned p=vb[i];fputc(p&255,o);fputc(p>>8&255,o);fputc(p>>16&255,o);}fclose(o);}
static uint32_t pcof(void){struct ARMCore*a=c->cpu;return a->gprs[15]-(a->executionMode==MODE_THUMB?4:8);}
static void regs(void){struct ARMCore*a=c->cpu;for(int i=0;i<16;i++)printf(" r%d=%08x",i,a->gprs[i]);printf(" vcount=%d\n",c->busRead16(c,0x04000006));}
int main(int ac,char**av){if(ac<3)return 2;setvbuf(stdout,0,_IOLBF,0);mLogSetDefaultLogger(&lg);c=mCoreFind(av[1]);if(!c)return 3;c->init(c);mCoreInitConfig(c,"gbarun");c->desiredVideoDimensions(c,&W,&H);vb=calloc(W*H,sizeof(color_t));c->setVideoBuffer(c,vb,W);if(!mCoreLoadFile(c,av[1]))return 4;
 struct VFile*sv=VFileMemChunk(0,0);c->loadSave(c,sv);
 FILE*s=!strcmp(av[2],"-")?stdin:fopen(av[2],"r");if(!s)return 5;char ln[1024];int up=0;
 while(fgets(ln,1024,s)){char*h=strchr(ln,'#');if(h)*h=0;char C[64]={0},a[512]={0},b[512]={0},d[512]={0},e[64]={0};if(sscanf(ln,"%63s %511s %511s %511s %63s",C,a,b,d,e)<1)continue;
  uint32_t A=strtoul(a,0,0),B=strtoul(b,0,0),D=strtoul(d,0,0);
  if(!strcmp(C,"save")){struct VFile*v=VFileOpen(a,O_RDONLY);if(!v){printf("no save %s\n",a);return 6;}size_t n=v->size(v);void*m=malloc(n);v->read(v,m,n);v->close(v);c->savedataRestore(c,m,n,true);printf("save loaded %zu\n",n);continue;}
  if(!up){c->reset(c);up=1;}
  if(!strcmp(C,"wait"))run(0,A);
  else if(!strcmp(C,"hold"))run(keys(a),B);
  else if(!strcmp(C,"tap")){run(keys(a),4);run(0,8);}
  else if(!strcmp(C,"taps"))for(uint32_t i=0;i<B;i++){run(keys(a),4);run(0,8);}
  else if(!strcmp(C,"shot")){shot(a);printf("[%ld] shot %s\n",fr,a);}
  else if(!strcmp(C,"reset"))c->reset(c);
  else if(!strcmp(C,"state_save")||!strcmp(C,"state_load")){int S=C[6]=='s';struct VFile*v=VFileOpen(a,S?O_CREAT|O_TRUNC|O_RDWR:O_RDONLY);if(!v){printf("state open fail %s\n",a);return 7;}bool ok=S?mCoreSaveStateNamed(c,v,SAVESTATE_SAVEDATA|SAVESTATE_RTC):mCoreLoadStateNamed(c,v,SAVESTATE_SAVEDATA|SAVESTATE_RTC);v->close(v);printf("[%ld] %s %s %s\n",fr,C,a,ok?"ok":"FAIL");if(!ok)return 8;}
  else if(!strcmp(C,"peek8"))printf("[%ld] peek8 %08x = %02x\n",fr,A,c->busRead8(c,A));
  else if(!strcmp(C,"peek16"))printf("[%ld] peek16 %08x = %04x\n",fr,A,c->busRead16(c,A));
  else if(!strcmp(C,"peek32"))printf("[%ld] peek32 %08x = %08x\n",fr,A,c->busRead32(c,A));
  else if(!strcmp(C,"poke8"))c->rawWrite8(c,A,-1,B);
  else if(!strcmp(C,"poke16"))c->rawWrite16(c,A,-1,B);
  else if(!strcmp(C,"poke32"))c->rawWrite32(c,A,-1,B);
  else if(!strcmp(C,"fill")){for(uint32_t i=0;i<B;i++)c->rawWrite8(c,A+i,-1,D);printf("[%ld] fill %08x %x %02x\n",fr,A,B,D);}
  else if(!strcmp(C,"checkfill")){uint32_t bad=0,first=0,last=0;for(uint32_t i=0;i<B;i++)if(c->busRead8(c,A+i)!=(uint8_t)D){if(!bad)first=A+i;last=A+i;bad++;}printf("[%ld] checkfill %08x %x: %u changed first=%08x last=%08x\n",fr,A,B,bad,first,last);}
  else if(!strcmp(C,"loadbin")){FILE*o=fopen(b,"rb");if(!o){printf("no file %s\n",b);return 6;}int ch;uint32_t i=0;while((ch=fgetc(o))!=EOF)c->rawWrite8(c,A+i++,-1,ch);fclose(o);printf("[%ld] loadbin %08x %u bytes\n",fr,A,i);}
  else if(!strcmp(C,"dump")){FILE*o=fopen(d,"wb");if(!o){printf("dump open fail %s\n",d);return 6;}for(uint32_t i=0;i<B;i++)fputc(c->busRead8(c,A+i),o);fclose(o);}
  else if(!strcmp(C,"sav_out")){void*m=0;size_t n=c->savedataClone(c,&m);FILE*o=fopen(a,"wb");fwrite(m,1,n,o);fclose(o);free(m);printf("sav %zu\n",n);}
  else if(!strcmp(C,"waitfor32")){int i,M=D;for(i=0;i<M&&c->busRead32(c,A)!=B;i++)run(0,1);printf("[%ld] waitfor32 %s after %d\n",fr,i<M?"ok":"TIMEOUT",i);}
  else if(!strcmp(C,"waitidle")){ // waitidle MAX [N] : until phase 5 and cursor idle for N (30) frames in a row
   int i,ok=0,M=A?A:6000,N=B?(int)B:30;for(i=0;i<M&&ok<N;i++){run(0,1);ok=(c->busRead16(c,0x0300357C)==5&&c->busRead8(c,0x030035EC)==0)?ok+1:0;}printf("[%ld] waitidle %s after %d\n",fr,ok>=N?"ok":"TIMEOUT",i);}
  else if(!strcmp(C,"idleb")){ // idleb MAX : the same, 60 frames with the animation pause counter 0 too, tapping B while busy (dialogue)
   int i,ok=0,M=A?A:9000;for(i=0;i<M&&ok<60;i++){run(0,1);ok=(c->busRead16(c,0x0300357C)==5&&c->busRead8(c,0x030035EC)==0&&c->busRead16(c,0x030043C8)==0)?ok+1:0;if(!ok&&i%24==23){run(2,4);run(0,4);i+=8;}}printf("[%ld] idleb %s after %d\n",fr,ok>=60?"ok":"TIMEOUT",i);}
  else if(!strcmp(C,"goto")){ // goto X Y : move the map cursor there, reading its position after every tap
   int i;for(i=0;i<120;i++){int cx=c->busRead16(c,0x030036A4),cy=c->busRead16(c,0x030036A6);if(cx==(int)A&&cy==(int)B)break;unsigned k=cx<(int)A?16:cx>(int)A?32:cy<(int)B?128:64;run(k,4);run(0,8);}run(0,10);if(i>=120)printf("[%ld] goto %u %u FAILED\n",fr,A,B);}
  else if(!strcmp(C,"watchw")){ // watchw ADDR LEN KEYS FRAMES : log PC of each change in range
   unsigned k=keys(d);int n=atoi(e);uint8_t*o=malloc(B);for(uint32_t i=0;i<B;i++)o[i]=c->busRead8(c,A+i);struct GBA*g=c->board;int lim=0;uint32_t f0=g->video.frameCounter;c->setKeys(c,k);while((int)(g->video.frameCounter-f0)<n&&lim<400){uint32_t p=pcof();struct ARMCore*q=c->cpu;uint32_t lr=q->gprs[14];c->step(c);for(uint32_t i=0;i<B;i++){uint8_t v=c->busRead8(c,A+i);if(v!=o[i]){printf("W %08x %02x->%02x pc=%08x lr=%08x\n",A+i,o[i],v,p,lr);o[i]=v;lim++;}}}fr+=n;free(o);}
  else if(!strcmp(C,"trace")){ // trace KEYS FRAMES OUTFILE : count executed PCs (call targets via bl) 
   unsigned k=keys(a);int n=B;static uint32_t*ct;static uint32_t iwc[0x4000];if(!ct)ct=malloc(0x200000*4);memset(ct,0,0x200000*4);memset(iwc,0,sizeof iwc);struct GBA*g=c->board;uint32_t f0=g->video.frameCounter;c->setKeys(c,k);while((int)(g->video.frameCounter-f0)<n){uint32_t p=pcof();if(p>=0x08000000&&p<0x08400000)ct[(p-0x08000000)>>1]++;else if(p>=0x03000000&&p<0x03008000)iwc[(p-0x03000000)>>1]++;c->step(c);}fr+=n;FILE*o=fopen(d,"w");for(int i=0;i<0x200000;i++)if(ct[i])fprintf(o,"%08x %u\n",0x08000000+i*2,ct[i]);for(int i=0;i<0x4000;i++)if(iwc[i])fprintf(o,"%08x %u\n",0x03000000+i*2,iwc[i]);fclose(o);}
  else if(!strcmp(C,"prof")){ // prof KEYS FRAMES OUTFILE : cycles attributed per PC (all regions), page summary
   unsigned k=keys(a);int n=B;struct GBA*g=c->board;uint32_t f0=g->video.frameCounter;c->setKeys(c,k);
   static uint64_t*cy;if(!cy)cy=calloc(0x10000000>>8,8);memset(cy,0,(0x10000000>>8)*8);uint64_t tot=0;
   while((int)(g->video.frameCounter-f0)<n){uint32_t p=pcof();uint64_t t0=mTimingGlobalTime(&g->timing);c->step(c);uint64_t d=mTimingGlobalTime(&g->timing)-t0;if(p<0x10000000)cy[p>>8]+=d;tot+=d;}
   fr+=n;FILE*o=fopen(d,"w");for(uint32_t i=0;i<(0x10000000>>8);i++)if(cy[i])fprintf(o,"%08x %llu\n",i<<8,(unsigned long long)(cy[i]/n));fclose(o);printf("[%ld] prof total/frame %llu\n",fr,(unsigned long long)(tot/n));}
  else if(!strcmp(C,"maxcycles")){ // maxcycles FROM TO KEYS FRAMES : every FROM->TO interval; prints count, max, sum
   unsigned k=keys(d);int n=atoi(e);struct GBA*g=c->board;uint32_t f0=g->video.frameCounter;int in=0,cnt=0;uint64_t t0=0,mx=0,sum=0;c->setKeys(c,k);
   while((int)(g->video.frameCounter-f0)<n){uint32_t p=pcof();if(!in&&p==A){in=1;t0=mTimingGlobalTime(&g->timing);}else if(in&&p==B){uint64_t dd=mTimingGlobalTime(&g->timing)-t0;in=0;cnt++;sum+=dd;if(dd>mx)mx=dd;}c->step(c);}
   fr+=n;printf("[%ld] maxcycles n=%d max=%llu sum=%llu\n",fr,cnt,(unsigned long long)mx,(unsigned long long)sum);}
  else if(!strcmp(C,"break")){ // break ADDR KEYS FRAMES HITS : print registers each time PC==ADDR
   unsigned k=keys(b);int n=D,hm=e[0]?atoi(e):1,hc=0;struct GBA*g=c->board;uint32_t f0=g->video.frameCounter;c->setKeys(c,k);while((int)(g->video.frameCounter-f0)<n&&hc<hm){if(pcof()==A){printf("BP %08x f+%d",A,(int)(g->video.frameCounter-f0));regs();hc++;}c->step(c);}printf("break %08x hits=%d\n",A,hc);}
  else if(!strcmp(C,"cycles")){ // cycles FROM TO KEYS FRAMES : cycles between first hit of FROM and next hit of TO
   unsigned k=keys(d);int n=atoi(e);struct GBA*g=c->board;uint32_t f0=g->video.frameCounter;int in=0;uint64_t t0=0;c->setKeys(c,k);while((int)(g->video.frameCounter-f0)<n){uint32_t p=pcof();if(!in&&p==A){in=1;t0=mTimingGlobalTime(&g->timing);}else if(in&&p==B){printf("CYCLES %llu\n",(unsigned long long)(mTimingGlobalTime(&g->timing)-t0));break;}c->step(c);}}
  else {fprintf(stderr,"unknown cmd %s\n",C);return 9;}
 }printf("end frame %ld\n",fr);return 0;}
