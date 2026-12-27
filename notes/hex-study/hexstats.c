/* Reads records from stdin: int32 w,h,mode then w*h signed cost bytes. mode 0: route check only, 1: also trips.
 * Rule: diagonal hex step open iff a flanking tile is enterable at cost <= lim (lim 0 = square, 100 = walls only, 200 = naive hex).
 * Output per record, for lim in {200,100,2,1}, parity 1: bad(connectivity differs from square) for parity 1 and 0, closed corners,
 * then (mode 1) trips>=6, over-a-third-shorter, worst ratio, sum square, sum hex, reach3sq... */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define N 4096
static signed char c[N]; static int w,h;
static const int L[4]={200,100,2,1};
static int nb(int i,int lim,int par,int*o){int x=i%w,y=i/w,n=0;
 if(x)o[n++]=i-1; if(x<w-1)o[n++]=i+1; if(y)o[n++]=i-w; if(y<h-1)o[n++]=i+w;
 if(lim){int e=((y&1)==par)?1:-1,a=x+e; if(a>=0&&a<w)for(int d=-1;d<=1;d+=2){int b=y+d; if(b<0||b>=h)continue;
  int f1=c[y*w+a],f2=c[b*w+x]; if(lim==200||(f1>0&&f1<=lim)||(f2>0&&f2<=lim))o[n++]=b*w+a;}}
 int k=0; for(int j=0;j<n;j++)if(c[o[j]]>0)o[k++]=o[j]; return k;}
static void label(int lim,int par,int*l){static int q[N];int n=0,o[6];for(int i=0;i<w*h;i++)l[i]=-1;
 for(int s=0;s<w*h;s++)if(c[s]>0&&l[s]<0){int a=0,b=0;q[b++]=s;l[s]=n;while(a<b){int k=nb(q[a++],lim,par,o);while(k--)if(l[o[k]]<0){l[o[k]]=n;q[b++]=o[k];}}n++;}}
static void dij(int s,int lim,int*d){ /* bucket queue, costs 1..7 */
 static int q[8][N*8];int cnt[8]={0},o[6],left=1;for(int i=0;i<w*h;i++)d[i]=1<<29;d[s]=0;q[0][cnt[0]++]=s;
 for(int v=0;left>0;v++){int b=v&7;for(int j=0;j<cnt[b];j++){int i=q[b][j];left--;if(d[i]!=v)continue;int k=nb(i,lim,1,o);
   while(k--){int t=v+c[o[k]];if(t<d[o[k]]){d[o[k]]=t;q[t&7][cnt[t&7]++]=o[k];left++;}}}cnt[b]=0;}}
int main(void){int H[3];while(fread(H,4,3,stdin)==3){w=H[0];h=H[1];if(w*h>N||fread(c,1,w*h,stdin)!=(size_t)(w*h))return 1;
 static int S[N],T[N],ds[N],dh[4][N];label(0,1,S);
 long n=0,ss=0,o3[4]={0},sh[4]={0};double wr[4]={1,1,1,1};
 if(H[2])for(int s=0;s<w*h;s++)if(c[s]>0){dij(s,0,ds);for(int m=0;m<4;m++)dij(s,L[m],dh[m]);
  for(int i=0;i<w*h;i++)if(S[i]==S[s]&&i!=s&&c[i]>0){ss+=ds[i];int six=ds[i]>=6;n+=six;for(int m=0;m<4;m++){sh[m]+=dh[m][i];
   if(six){double r=(double)dh[m][i]/ds[i];o3[m]+=r<2.0/3-1e-9;if(r<wr[m])wr[m]=r;}}}}
 for(int m=0;m<4;m++){int bad[2];for(int p=1;p>=0;p--){label(L[m],p,T);bad[p]=0;for(int i=0;i<w*h;i++)if(S[i]!=T[i])bad[p]=1;}
  int cl=0;for(int y=0;y<h-1;y++)for(int x=0;x<w;x++){int a=x+((y&1)?1:-1);if(a<0||a>=w||c[y*w+x]<=0||c[(y+1)*w+a]<=0)continue;
   int f1=c[y*w+a],f2=c[(y+1)*w+x];if(!((f1>0&&f1<=L[m])||(f2>0&&f2<=L[m])))cl++;}
  printf("%d %d %d %ld %ld %.4f %ld %ld ",bad[1],bad[0],cl,n,o3[m],wr[m],ss,sh[m]);}
 puts("");}return 0;}
