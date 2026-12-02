#include <stdio.h>
#include <string.h>
#include "hi5622_mgmt_logic.h"
#include "hi5622_vap_set_mac.h"

static int fails, checks;
static void ck(int cond, const char *m) { checks++; if (!cond) { fails++; printf("FAIL: %s\n", m); } }
static void eqi(int got, int want, const char *m) { checks++; if (got != want) { fails++; printf("FAIL: %s got=%d want=%d\n", m, got, want); } }
static void equ(unsigned got, unsigned want, const char *m) { checks++; if (got != want) { fails++; printf("FAIL: %s got=0x%x want=0x%x\n", m, got, want); } }

int main(void) {
    himg_u32 fl;
    int i;
    /* wire guard boundaries */
    { himg_u32 v[] = {0,1,59};
      for (i=0;i<3;i++) eqi(himg_id13_frame_len(v[i], &fl), -EINVAL, "wire<60 guard");
    }
    eqi(himg_id13_frame_len(60,&fl), 0, "wire 60 valid"); equ(fl, 0, "wire 60 -> 0");
    eqi(himg_id13_frame_len(0xffff,&fl), 0, "wire 0xffff valid"); equ(fl, 0xffc3, "wire 0xffff -> 65475");
    eqi(himg_id13_frame_len(0x10000,&fl), -EINVAL, "wire >0xffff guard");
    eqi(himg_id13_size_class(59,&fl), -EINVAL, "class wire 59 guard");
    eqi(himg_id13_size_class(60,&fl), HIMG_ID13_CLASS_OTHER, "class wire 60 OTHER");
    /* exact required cases */
    eqi(himg_id13_size_class(90,&fl), HIMG_ID13_CLASS_AUTH30, "wire 90 AUTH30"); equ(fl,30,"frame 30");
    eqi(himg_id13_size_class(251,&fl), HIMG_ID13_CLASS_B160_511, "wire 251 B160_511"); equ(fl,191,"frame 191");
    eqi(himg_id13_size_class(102,&fl), HIMG_ID13_CLASS_B40_79, "wire 102 B40_79"); equ(fl,42,"frame 42");
    eqi(himg_id13_size_class(84,&fl), HIMG_ID13_CLASS_B24_39, "wire 84 B24_39"); equ(fl,24,"frame 24");
    eqi(himg_id13_size_class(660,&fl), HIMG_ID13_CLASS_OTHER, "wire 660 OTHER"); equ(fl,600,"frame 600");
    eqi(himg_id13_size_class(0x10000,&fl), -EINVAL, "class wire 0x10000 guard");
    /* exhaustive boundary sweep: every wire in [0,1200] maps and frame = wire-60 for valid */
    for (i=0;i<=1200;i++) {
        himg_u32 f2=0;
        int rc = himg_id13_size_class((himg_u32)i, &f2);
        if (i < 60) { if (rc != -EINVAL) { fails++; printf("FAIL sweep guard i=%d rc=%d\n", i, rc);} }
        else {
            if (rc < 0 || f2 != (himg_u32)(i-60)) { fails++; printf("FAIL sweep i=%d rc=%d f=%u\n",i,rc,f2); }
            /* bucket consistency */
            { int b = himg_id13_bucket(f2); int c;
              if (f2==30) c = HIMG_ID13_CLASS_AUTH30;
              else switch (b) { case HIMG_ID13_BUCKET_B24_39: c=HIMG_ID13_CLASS_B24_39; break;
                case HIMG_ID13_BUCKET_B40_79: c=HIMG_ID13_CLASS_B40_79; break;
                case HIMG_ID13_BUCKET_B80_159: c=HIMG_ID13_CLASS_B80_159; break;
                case HIMG_ID13_BUCKET_B160_511: c=HIMG_ID13_CLASS_B160_511; break;
                default: c=HIMG_ID13_CLASS_OTHER; }
              if (b < HIMG_ID13_BUCKET_B24_39 || b > HIMG_ID13_BUCKET_BOTHER) { fails++; printf("FAIL bucket range f=%u\n", f2); }
              if (c != rc) { fails++; printf("FAIL sweep class/bucket disagree i=%d f=%u rc=%d c=%d\n", i,f2,rc,c); }
            }
        }
        checks++;
    }
    /* bucket exact boundaries */
    eqi(himg_id13_bucket(0), HIMG_ID13_BUCKET_BOTHER, "b0");
    eqi(himg_id13_bucket(23), HIMG_ID13_BUCKET_BOTHER, "b23");
    eqi(himg_id13_bucket(24), HIMG_ID13_BUCKET_B24_39, "b24");
    eqi(himg_id13_bucket(39), HIMG_ID13_BUCKET_B24_39, "b39");
    eqi(himg_id13_bucket(40), HIMG_ID13_BUCKET_B40_79, "b40");
    eqi(himg_id13_bucket(79), HIMG_ID13_BUCKET_B40_79, "b79");
    eqi(himg_id13_bucket(80), HIMG_ID13_BUCKET_B80_159, "b80");
    eqi(himg_id13_bucket(159), HIMG_ID13_BUCKET_B80_159, "b159");
    eqi(himg_id13_bucket(160), HIMG_ID13_BUCKET_B160_511, "b160");
    eqi(himg_id13_bucket(511), HIMG_ID13_BUCKET_B160_511, "b511");
    eqi(himg_id13_bucket(512), HIMG_ID13_BUCKET_BOTHER, "b512");
    eqi(himg_id13_bucket(0xffffffffu), HIMG_ID13_BUCKET_BOTHER, "bmax");
    /* snapshot decode */
    { struct himg_auth_snapshot s; himg_u32 seq_sa01 = 0x00021234u, sa25 = 0x01356968u;
      memset(&s,0,sizeof(s));
      eqi(himg_auth_snapshot_decode(0xdeadbeefu, seq_sa01, sa25, 0x44u, &s), 0, "snap decode rc");
      equ(s.ts, 0xdeadbeefu, "snap ts"); equ(s.seq, 0x1234u, "snap seq"); equ(s.dur, 0x44u, "snap dur");
      ck(s.sa[0]==2&&s.sa[1]==0&&s.sa[2]==0x68&&s.sa[3]==0x69&&s.sa[4]==0x35&&s.sa[5]==1, "snap SA");
      eqi(himg_auth_snapshot_decode(0,0,0,0,NULL), -EINVAL, "snap NULL");
      { char m[18]; eqi(himg_mac_to_str(s.sa,m,sizeof m),17,"mac len"); ck(!strcmp(m,"02:00:68:69:35:01"),"mac str");
        { himg_u8 sa2[6]={0xaa,0xbb,0xcc,0xdd,0xee,0xff}; char m2[18]; himg_mac_to_str(sa2,m2,sizeof m2);
          ck(!strcmp(m2,"aa:bb:cc:dd:ee:ff"),"mac hex lower"); }
        eqi(himg_mac_to_str(s.sa,m,17), -ENOSPC, "mac short buf");
        eqi(himg_mac_to_str(NULL,m,18), -EINVAL, "mac null");
      }
    }
    /* pair-B constants */
    eqi(himg_vap_set_mac_pairb_constants_ok(), 0, "pairb constants");
    equ(HI5622_VAP_SET_MAC_SMAC_CHAIN_B0, 0x400420ecu, "chain b0");
    equ(HI5622_VAP_SET_MAC_SMAC_PAIR_B0_CA, 0x400420f4u, "pairb0");
    equ(HI5622_VAP_SET_MAC_SMAC_PAIR_B0_CA+HI5622_VAP_SET_MAC_SMAC_PAIR_B_W1_OFF, 0x400420f8u, "pairb0 w1");
    ck(HI5622_VAP_SET_MAC_SMAC_CHAIN_B0 + 0x00f4u == 0x400421e0u, "historic bug addr");
    printf("INDEP: %d checks, %d failed\n", checks, fails);
    return fails ? 1 : 0;
}
