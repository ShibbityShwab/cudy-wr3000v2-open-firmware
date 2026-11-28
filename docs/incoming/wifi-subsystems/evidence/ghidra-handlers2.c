/* ===== FUN_00081694 @ 00081694  g0-id00 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00081694(undefined4 param_1,undefined4 param_2,undefined4 param_3,undefined4 param_4)

{
  FUN_00042c28(_DAT_000816a4,0x134,param_3,param_4,param_4);
  return 0;
}



/* ===== FUN_00043d58 @ 00043d58  g0-id01-config-event ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

int FUN_00043d58(int param_1)

{
  byte bVar1;
  int iVar2;
  int iVar3;
  uint uVar4;
  undefined4 uVar5;
  int iVar6;
  int iVar7;
  
  if (param_1 == 0) {
    uVar5 = 0xa12;
    uVar4 = _DAT_00043e14;
  }
  else {
    iVar2 = FUN_000409ea();
    iVar3 = FUN_000fe578(0,*(undefined1 *)(iVar2 + 3));
    if (iVar3 != 0) {
      iVar7 = 0;
      do {
        iVar6 = _DAT_00043e18 + iVar7;
        iVar7 = iVar7 + 8;
        if (*(short *)(_DAT_00043e18 + iVar7 + -8) == *(short *)(iVar2 + 0x14)) goto LAB_00043dce;
      } while (iVar7 != 0x6c8);
      iVar7 = 0;
      do {
        iVar6 = _DAT_00043e1c + iVar7;
        iVar7 = iVar7 + 8;
        if (*(short *)(_DAT_00043e1c + iVar7 + -8) == *(short *)(iVar2 + 0x14)) goto LAB_00043dce;
      } while (iVar7 != 0x2c0);
      bVar1 = *(byte *)(iVar2 + 3);
      uVar5 = 0xa2c;
      goto LAB_00043dde;
    }
    uVar5 = 0xa1e;
    uVar4 = _DAT_00043e14 | (*(byte *)(iVar2 + 3) & 0xf) << 0x18;
  }
  FUN_00042c28(uVar4,uVar5);
  return 100;
LAB_00043dce:
  if (*(code **)(iVar6 + 4) != (code *)0x0) {
    iVar3 = (**(code **)(iVar6 + 4))(iVar3,*(undefined1 *)(iVar2 + 0x16),iVar2 + 0x18);
    if (iVar3 == 0) {
      return 0;
    }
    FUN_00041df4(_DAT_00043e20 | (*(byte *)(iVar2 + 3) & 0xf) << 0x18,0xa3f,iVar3,
                 *(undefined2 *)(iVar2 + 0x14));
    return iVar3;
  }
  uVar5 = 0xa36;
  bVar1 = *(byte *)(iVar2 + 3);
LAB_00043dde:
  FUN_00041f90(_DAT_00043e14 | (bVar1 & 0xf) << 0x18,uVar5);
  return 1000;
}



/* ===== FUN_000d6068 @ 000d6068  g0-id02-alg-cfg ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

int FUN_000d6068(int param_1)

{
  short sVar1;
  uint uVar2;
  int iVar3;
  byte *pbVar4;
  int iVar5;
  ushort uVar6;
  undefined4 uVar7;
  uint uVar8;
  code *pcVar9;
  int iVar10;
  
  if (param_1 == 0) {
    uVar7 = 0x14a;
  }
  else {
    iVar3 = FUN_000409ea();
    pbVar4 = (byte *)FUN_000bc5d6(*(undefined1 *)(iVar3 + 3));
    uVar2 = _DAT_000d6124;
    iVar5 = _DAT_000d6120;
    if (pbVar4 != (byte *)0x0) {
      uVar6 = 0;
      do {
        uVar8 = (uint)uVar6;
        iVar10 = uVar8 * 8;
        sVar1 = *(short *)(_DAT_000d6120 + iVar10 + 0x1b0);
        if (sVar1 == 0x1451) break;
        uVar6 = uVar6 + 1;
      } while (*(short *)(iVar3 + 0x14) != sVar1);
      FUN_00041cde((*pbVar4 & 0xf) << 0x18 | _DAT_000d6124,0x163,*(short *)(iVar3 + 0x14),uVar8,
                   0x1451);
      if (sVar1 == 0x1451) {
        return 1000;
      }
      pcVar9 = *(code **)(iVar5 + iVar10 + 0x1b4);
      iVar5 = (*pcVar9)(pbVar4,*(undefined2 *)(iVar3 + 0x16),iVar3 + 0x18,pcVar9,
                        *(undefined4 *)(iVar3 + 0xc),*(undefined4 *)(iVar3 + 0x10));
      if (iVar5 == 0) {
        return 0;
      }
      FUN_00041df4((*(byte *)(iVar3 + 3) & 0xf) << 0x18 | uVar2,0x172,iVar5,
                   *(undefined2 *)(iVar3 + 0x14));
      return iVar5;
    }
    uVar7 = 0x156;
  }
  FUN_00042c28(_DAT_000d611c,uVar7);
  return 100;
}



/* ===== FUN_000b5fe0 @ 000b5fe0  g0-id03 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_000b5fe0(int param_1)

{
  byte bVar1;
  int iVar2;
  int iVar3;
  byte *pbVar4;
  undefined4 uVar5;
  
  if (param_1 == 0) {
    uVar5 = 0x337;
  }
  else {
    iVar2 = FUN_000409ea();
    iVar3 = FUN_000961ae(*(undefined1 *)(iVar2 + 3));
    if (iVar3 != 0) {
      bVar1 = *(byte *)(iVar2 + 0x12);
      if (3 < bVar1) {
        return 0x8b2d;
      }
      if (bVar1 == 0) {
        **(undefined4 **)(iVar2 + 0xc) = *(undefined4 *)(iVar2 + 0x14);
        return 0;
      }
      if (bVar1 != 2) {
        if (bVar1 == 1) {
          uVar5 = **(undefined4 **)(iVar2 + 0xc);
        }
        else {
          if (bVar1 != 3) {
            return 0;
          }
          uVar5 = 0;
        }
        iVar3 = FUN_00102822(4,6);
        if (iVar3 == 0) {
          uVar5 = 0x357;
          goto LAB_000b5fe8;
        }
        pbVar4 = (byte *)FUN_000409ea();
        pbVar4[6] = 0;
        *pbVar4 = *pbVar4 & 0xf0 | 1;
        pbVar4[7] = 0;
        pbVar4[1] = pbVar4[1] & 0xf | *(byte *)(iVar2 + 1) & 0xf0;
        pbVar4[2] = *(byte *)(iVar2 + 2);
        bVar1 = *(byte *)(iVar2 + 3);
        pbVar4[8] = 0;
        pbVar4[3] = bVar1;
        *(undefined4 *)(pbVar4 + 0xc) = uVar5;
        iVar2 = FUN_00102760(iVar3);
        if (iVar2 != 0) {
          thunk_FUN_000beff8(iVar3);
          FUN_00041f90(_DAT_000b6098,0x368,iVar2);
        }
      }
      return 0;
    }
    uVar5 = 0x340;
  }
LAB_000b5fe8:
  FUN_00042c28(_DAT_000b6094,uVar5);
  return 100;
}



/* ===== FUN_000601fc @ 000601fc  g0-id06 ===== */

int FUN_000601fc(int param_1)

{
  byte bVar1;
  short sVar2;
  char cVar3;
  byte bVar4;
  int iVar5;
  int iVar6;
  undefined4 uVar7;
  ushort *puVar8;
  byte *pbVar9;
  uint uVar10;
  int iVar11;
  int iVar12;
  short *psVar13;
  int iVar14;
  int iVar15;
  ushort uVar16;
  undefined4 uVar17;
  undefined1 uVar18;
  uint uVar19;
  byte bVar20;
  undefined2 uVar21;
  int iVar22;
  int iVar23;
  uint uVar24;
  uint uVar25;
  int iVar26;
  byte *pbVar27;
  undefined8 uVar28;
  ushort uStack_2e;
  undefined4 auStack_2c [2];
  
  if (param_1 == 0) {
    uVar17 = 0x957;
    uVar19 = DAT_000604fc;
LAB_0006020c:
    FUN_00042c28(uVar19,uVar17);
    return 100;
  }
  iVar5 = FUN_000409ea();
  iVar6 = FUN_000bee68(1,*(undefined2 *)(iVar5 + 4));
  if (iVar6 == 0) {
    uVar17 = 0x95f;
    uVar19 = DAT_00060500;
    goto LAB_0006020c;
  }
  uVar17 = FUN_000409ea();
  uVar21 = *(undefined2 *)(iVar5 + 4);
  uVar7 = FUN_000409ea(param_1);
  uVar28 = FUN_000c1e44(uVar17,uVar21,uVar7,*(undefined2 *)(iVar5 + 4));
  uVar19 = (uint)uVar28;
  if (uVar19 != 0) {
    uVar17 = 0x965;
LAB_00060258:
    uVar10 = DAT_000604fc;
LAB_00060292:
    FUN_00041f90(uVar10,uVar17,uVar19);
    FUN_000beff8(iVar6);
    return 0x8b2d;
  }
  iVar5 = FUN_000409ea(iVar6,(int)((ulonglong)uVar28 >> 0x20),0);
  puVar8 = (ushort *)FUN_00040cba(iVar6);
  pbVar9 = (byte *)FUN_000961ae(*(undefined1 *)(iVar5 + 3));
  if ((pbVar9 == (byte *)0x0) || (iVar22 = *(int *)(pbVar9 + 0x4b8), iVar22 == 0)) {
    uVar17 = 0x972;
    uVar19 = (uint)*(byte *)(iVar5 + 3);
    uVar10 = DAT_000604fc | (uVar19 & 0xf) << 0x18;
    goto LAB_00060292;
  }
  if (puVar8 == (ushort *)0x0) {
    uVar17 = 0x913;
    uVar19 = DAT_00060504;
    goto LAB_0006020c;
  }
  if ((char)puVar8[2] == '\x01') {
    uVar19 = (uint)*puVar8;
    if (*(char *)((int)puVar8 + 5) != '\v') {
      if (uVar19 < 0x20) {
        FUN_00041f90(DAT_000604fc,0x8de,uVar19);
        iVar15 = 0x8b2d;
      }
      else {
        iVar11 = FUN_00040cce(iVar6);
        iVar11 = (byte)puVar8[1] + uVar19 + -0x20 + iVar11;
        switch(*(undefined1 *)((int)puVar8 + 5)) {
        case 0:
        case 5:
          if (iVar11 == 0) {
            uVar17 = 0x80;
            uVar19 = DAT_0006050c;
LAB_00060338:
            FUN_00042c28(uVar19,uVar17);
            goto LAB_0006033c;
          }
          uVar19 = (uint)*(byte *)(iVar11 + 7);
          iVar12 = FUN_000d6a1e(*(undefined2 *)(iVar11 + 2));
          if (iVar12 == 0) {
            uVar17 = 0x89;
            uVar19 = (uint)*(ushort *)(iVar11 + 2);
            uVar10 = DAT_00060510;
LAB_00060354:
            FUN_00041f90(uVar10,uVar17,uVar19);
            goto LAB_0006033c;
          }
          if (uVar19 < 8) {
            iVar23 = uVar19 * 0x20;
            if (*(char *)(iVar12 + iVar23 + 0xfe) != '\0') {
              FUN_00041f90(DAT_00060510,0x94,uVar19);
              FUN_0005fec0(iVar22,iVar12,uVar19);
            }
            FUN_000c1e0c(iVar23 + 0xfc + iVar12,0xc,0);
            iVar15 = iVar12 + iVar23;
            *(undefined2 *)(iVar15 + 0xfe) = 0x101;
            *(undefined1 *)(iVar15 + 0x101) = *(undefined1 *)(iVar11 + 0x14);
            *(undefined1 *)(iVar15 + 0x102) = *(undefined1 *)(iVar11 + 0x15);
            *(undefined2 *)(iVar15 + 0xfc) = *(undefined2 *)(iVar11 + 0xc);
            *(undefined2 *)(iVar12 + uVar19 * 0x20 + 0x104) = *(undefined2 *)(iVar11 + 0x10);
            uVar18 = 0;
            if (*(char *)(iVar12 + 0x52) != '\0') {
              uVar18 = 2;
            }
            *(undefined1 *)(iVar15 + 0x100) = uVar18;
            iVar15 = FUN_00040cba(iVar6);
            if (iVar15 == 0) {
              uVar17 = 0xab;
              goto LAB_000603fc;
            }
            if (*(char *)(iVar15 + 5) == '\x05') {
              FUN_000beff8(iVar6);
              return 0;
            }
            bVar20 = *(byte *)(iVar11 + 7);
            psVar13 = (short *)FUN_00040cba(iVar6);
            sVar2 = *(short *)(iVar11 + 4);
            iVar14 = FUN_000d6a1e(*(undefined2 *)(iVar11 + 2));
            if (iVar14 == 0) {
              uVar19 = (uint)*(ushort *)(iVar11 + 2);
              uVar17 = 0x4f;
              uVar10 = (*pbVar9 & 0xf) << 0x18 | 0x20160d06;
              goto LAB_00060354;
            }
            iVar15 = FUN_00040ce2(iVar6);
            *(undefined2 *)(iVar15 + 7) = 0;
            *(undefined2 *)((int)psVar13 + 9) = *(undefined2 *)(iVar14 + 0x18);
            *(byte *)((int)psVar13 + 7) = bVar20 & 0xf | 0x50;
            FUN_0009480c(iVar23 + 0xec + iVar12);
            *psVar13 = sVar2 - (ushort)*(byte *)(psVar13 + 1);
            iVar15 = FUN_000bfe54(iVar22,pbVar9,iVar6);
            if (iVar15 == 0) {
              uVar16 = *(ushort *)(iVar12 + iVar23 + 0xfc);
              uVar21 = *(undefined2 *)(iVar11 + 2);
              uVar17 = 0x6c;
              uVar19 = (*pbVar9 & 0xf) << 0x18 | 0x20160d06;
              goto LAB_000604e2;
            }
            FUN_0005fec0(iVar22,iVar14,bVar20);
            FUN_00041df4((*pbVar9 & 0xf) << 0x18 | 0x20160d06,0x68,bVar20,
                         *(undefined2 *)(iVar11 + 2));
          }
          else {
            FUN_00041f90(DAT_0006050c,0x8d,uVar19);
            iVar15 = 0x65;
          }
          break;
        case 1:
          if (iVar11 == 0) {
            uVar17 = 0x13b;
            uVar19 = DAT_0006050c | (*pbVar9 & 0xf) << 0x18;
            goto LAB_00060338;
          }
          uVar19 = (uint)*(byte *)(iVar11 + 7);
          cVar3 = *(char *)(iVar11 + 9);
          iVar12 = FUN_000d6a1e(*(undefined2 *)(iVar11 + 2));
          if (iVar12 == 0) {
            uVar17 = 0x144;
            bVar20 = *pbVar9;
LAB_00060536:
            uVar10 = DAT_000607d4 | (bVar20 & 0xf) << 0x18;
            goto LAB_00060354;
          }
          if (cVar3 == '\0') {
            uVar10 = (uint)*(byte *)(iVar11 + 7);
            iVar15 = iVar12 + uVar19 * 0x20;
            uVar16 = *(ushort *)(iVar11 + 10);
            uVar21 = *(undefined2 *)(iVar11 + 0xc);
            if (*(char *)(iVar15 + 0x108) != '\0') {
              FUN_000b28fc(*(undefined4 *)(pbVar9 + 0x4b0),*(undefined2 *)(iVar12 + 0x18),uVar10);
            }
            *(undefined1 *)(iVar15 + 0x108) = 2;
            bVar20 = *(byte *)(iVar11 + 0x15);
            pbVar27 = (byte *)(iVar12 + 0x12);
            *(byte *)(iVar15 + 0x109) = bVar20;
            if ((*(char *)(iVar22 + 0x5e) != '\0') && (pbVar9[0x3e9] == 2)) {
              pbVar27 = *(byte **)(pbVar9 + 400);
            }
            uVar19 = (uint)*(ushort *)(iVar12 + 0x18);
            uVar24 = (*(byte *)(iVar12 + 0x45) & 0x7f) >> 6;
            uVar17 = *(undefined4 *)(pbVar9 + 0x4b0);
            uStack_2e = 0;
            auStack_2c[0] = 0;
            if ((uVar19 < 0x80) && (uVar10 < 8)) {
              iVar23 = FUN_000b073a(DAT_000607e0,0x70,&uStack_2e);
              iVar15 = DAT_000607e8;
              if (iVar23 == 0) {
                uVar25 = (uint)uStack_2e;
                iVar14 = uVar25 * 0x28;
                FUN_000c1e0c(DAT_000607e8 + iVar14,0x28,0,0x28);
                iVar23 = FUN_000b286c(uVar17,auStack_2c);
                iVar26 = DAT_000607ec + (uVar19 * 0x28 + uVar10 + 0x10) * 2;
                *(ushort *)(iVar26 + 4) = *(ushort *)(iVar26 + 4) & 0xf000 | uStack_2e & 0xfff;
                bVar1 = *(byte *)(iVar15 + iVar14);
                bVar20 = bVar20 & 1;
                bVar4 = bVar1 & 0xfe | bVar20;
                *(byte *)(iVar14 + iVar15) = bVar4;
                if (uVar24 == 0) {
                  bVar20 = bVar4 | 2;
                }
                else {
                  bVar20 = bVar1 & 0xfc | bVar20;
                }
                *(byte *)(iVar14 + iVar15) = bVar20;
                iVar15 = uVar25 * 0x28 + iVar15;
                *(char *)(iVar15 + 1) = (char)uVar21 + -1;
                *(ushort *)(iVar15 + 4) = *(ushort *)(iVar15 + 4) & 0xf000 | uVar16 & 0xfff;
                *(ushort *)(iVar15 + 6) = *(ushort *)(iVar15 + 6) & 0xf000 | uVar16 & 0xfff;
                iVar15 = DAT_000607ec + (uVar19 * 0x28 + uVar10 + 0x10) * 2;
                *(byte *)(iVar15 + 5) = *(byte *)(iVar15 + 5) | 0x80;
                if (iVar23 == 0) {
                  FUN_000b285c(uVar17,auStack_2c[0]);
                  goto LAB_000605c2;
                }
                uVar17 = 0x4d3;
              }
              else {
                uVar17 = 0x4b9;
              }
              FUN_00042c28(DAT_000607e4,uVar17);
            }
            else {
              FUN_00041df4(DAT_000607d8,0x4b0,uVar19,uVar10);
            }
LAB_000605c2:
            uVar25 = DAT_000607dc;
            FUN_00041c70((*pbVar9 & 0xf) << 0x18 | DAT_000607dc,0x125,uVar19,uVar10,uVar21,uVar16);
            if (pbVar27 == (byte *)0x0) {
              iVar15 = 0;
            }
            else {
              iVar15 = (uint)pbVar27[3] +
                       (uint)pbVar27[1] * 0x10000 + (uint)*pbVar27 * 0x1000000 +
                       (uint)pbVar27[2] * 0x100;
            }
            FUN_00041df4((*pbVar9 & 0xf) << 0x18 | uVar25,0x128,uVar24,iVar15);
          }
          uVar17 = *(undefined4 *)(iVar11 + 10);
          bVar20 = *(byte *)(iVar11 + 7);
          uVar18 = *(undefined1 *)(iVar11 + 9);
          psVar13 = (short *)FUN_00040cba(iVar6);
          if (psVar13 == (short *)0x0) {
            uVar17 = 0xd6;
            goto LAB_000603fc;
          }
          *(undefined2 *)((int)psVar13 + 9) = *(undefined2 *)(iVar12 + 0x18);
          *(byte *)((int)psVar13 + 7) = *(byte *)((int)psVar13 + 7) & 0xf | 0x50;
          *psVar13 = *(short *)(iVar11 + 4) - (ushort)*(byte *)(psVar13 + 1);
          *(byte *)((int)psVar13 + 7) = *(byte *)((int)psVar13 + 7) & 0xf0 | bVar20 & 0xf;
          iVar15 = FUN_000bfe54(iVar22,pbVar9,iVar6);
          if (iVar15 == 0) {
            FUN_00041c70(DAT_000607dc | (*pbVar9 & 0xf) << 0x18,0xeb,bVar20,
                         *(undefined2 *)(iVar12 + 0x18),uVar18,uVar17);
            return 0;
          }
          FUN_00041f90(DAT_000607dc | (*pbVar9 & 0xf) << 0x18,0xe5,iVar15);
          break;
        case 2:
          if (iVar11 != 0) {
            iVar12 = FUN_000d6a1e(*(undefined2 *)(iVar11 + 2));
            if (iVar12 == 0) {
              bVar20 = *pbVar9;
              uVar19 = (uint)*(ushort *)(iVar11 + 2);
              uVar17 = 0x16d;
              goto LAB_00060536;
            }
            uVar19 = (uint)*(byte *)(iVar11 + 7);
            if (*(char *)(iVar11 + 8) == '\0') {
              FUN_0005ff06(iVar12,iVar12 + uVar19 * 0x20 + 0x108);
            }
            else {
              FUN_0005fec0(iVar22,iVar12,uVar19);
            }
            psVar13 = (short *)FUN_00040cba(iVar6);
            if (psVar13 != (short *)0x0) {
              *(undefined2 *)((int)psVar13 + 9) = *(undefined2 *)(iVar12 + 0x18);
              *(byte *)((int)psVar13 + 7) = *(byte *)((int)psVar13 + 7) & 0xf | 0x50;
              *psVar13 = *(short *)(iVar11 + 4) - (ushort)*(byte *)(psVar13 + 1);
              *(byte *)((int)psVar13 + 7) =
                   *(byte *)((int)psVar13 + 7) & 0xf0 | *(byte *)(iVar11 + 7) & 0xf;
              iVar15 = FUN_000bfe54(iVar22,pbVar9,iVar6);
              uVar21 = *(undefined2 *)(iVar12 + 0x18);
              bVar20 = *(byte *)(iVar12 + uVar19 * 0x20 + 0xec);
              if (iVar15 == 0) {
                uVar16 = (ushort)*(byte *)(iVar11 + 8);
                uVar19 = DAT_000608b4 | (uint)*pbVar9 << 0x18 & 0xf000000;
                uVar17 = 0x195;
LAB_000604e2:
                FUN_00041cde(uVar19,uVar17,bVar20,uVar21,uVar16);
                return 0;
              }
              FUN_00041cde(DAT_000608b4 | (uint)*pbVar9 << 0x18 & 0xf000000,399,iVar15,bVar20,uVar21
                          );
              break;
            }
            uVar17 = 0x17d;
LAB_000603fc:
            uVar19 = DAT_00060514;
            goto LAB_00060338;
          }
          FUN_00041c70(DAT_000607f0,0x165,0,0,0,1);
LAB_0006033c:
          iVar15 = 100;
          break;
        default:
          goto switchD_00060322_caseD_3;
        }
        FUN_00041df4(DAT_00060508 | (*pbVar9 & 0xf) << 0x18,0x8fe,iVar15,
                     *(undefined1 *)((int)puVar8 + 5));
      }
      uVar17 = 0x924;
      uVar19 = DAT_00060508 | (*(byte *)(iVar5 + 3) & 0xf) << 0x18;
      goto LAB_000602fc;
    }
    if (uVar19 < 3) {
      uVar17 = 0x8b7;
      goto LAB_00060258;
    }
  }
switchD_00060322_caseD_3:
  if (-1 < (int)((uint)(byte)puVar8[0x10] << 0x1f)) {
    *(byte *)((int)puVar8 + 7) = *(byte *)((int)puVar8 + 7) & 0xf | 0x50;
  }
  if (((puVar8[0x18] & 0xfc) == 0xb0) &&
     (iVar5 = FUN_00094728(0,*(undefined2 *)((int)puVar8 + 9)), iVar5 != 0)) {
    FUN_0009488c(iVar22,iVar5);
  }
  iVar15 = FUN_000bfe54(iVar22,pbVar9,iVar6);
  if (iVar15 == 0) {
    return 0;
  }
  uVar17 = 0x941;
  uVar19 = DAT_000608b8;
LAB_000602fc:
  FUN_00041f90(uVar19,uVar17,iVar15);
  FUN_000beff8(iVar6);
  return iVar15;
}



/* ===== FUN_0009832c @ 0009832c  g0-id07 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

int FUN_0009832c(int param_1)

{
  undefined1 uVar1;
  undefined1 uVar2;
  undefined2 uVar3;
  int iVar4;
  byte *pbVar5;
  int iVar6;
  uint uVar7;
  byte *pbVar8;
  undefined4 uVar9;
  ushort uVar10;
  byte *pbVar11;
  uint uVar12;
  int iVar13;
  byte bVar14;
  int iVar15;
  undefined1 *puVar16;
  byte bVar17;
  byte *pbVar18;
  int iVar19;
  undefined2 uStack_58;
  undefined2 uStack_56;
  undefined1 uStack_54;
  undefined1 uStack_53;
  undefined2 uStack_52;
  undefined1 *puStack_50;
  byte *pbStack_4c;
  undefined1 uStack_48;
  undefined1 uStack_47;
  ushort uStack_46;
  byte bStack_44;
  byte bStack_43;
  undefined2 uStack_42;
  undefined1 uStack_40;
  undefined1 uStack_3f;
  undefined2 uStack_3e;
  undefined1 uStack_3c;
  byte bStack_3b;
  byte bStack_3a;
  byte bStack_39;
  byte bStack_38;
  char cStack_37;
  char cStack_36;
  undefined1 uStack_35;
  ushort uStack_34;
  
  if (param_1 == 0) {
    uVar9 = 0x64b;
    uVar7 = _DAT_000985cc;
    goto LAB_0009833a;
  }
  iVar4 = FUN_000409ea();
  uVar10 = *(ushort *)(iVar4 + 0xc);
  pbVar5 = (byte *)FUN_000961ae(*(undefined1 *)(iVar4 + 3));
  if (((pbVar5 == (byte *)0x0) || (*(int *)(pbVar5 + 0x4b8) == 0)) ||
     (*(int *)(pbVar5 + 0x4b0) == 0)) {
    uVar9 = 0x656;
    uVar10 = (ushort)*(byte *)(iVar4 + 3);
    uVar7 = _DAT_000985d0;
LAB_00098368:
    FUN_00041f90(uVar7,uVar9,uVar10);
    return 100;
  }
  iVar6 = func_0x00094588(uVar10);
  if (iVar6 == 0) {
    uVar9 = 0x65f;
    uVar7 = _DAT_000985d0 | (*pbVar5 & 0xf) << 0x18;
    goto LAB_00098368;
  }
  uVar3 = *(undefined2 *)(iVar4 + 0xc);
  uVar1 = *(undefined1 *)(iVar4 + 2);
  uVar2 = *(undefined1 *)(iVar4 + 3);
  iVar15 = *(int *)(pbVar5 + 0x4b8);
  *(byte *)(iVar6 + 0x1f) = *(byte *)(iVar4 + 1) >> 4;
  *(undefined1 *)(iVar6 + 0x1e) = uVar1;
  *(short *)(iVar6 + 0x1a) = *(short *)(iVar6 + 0x18) + 1;
  *(undefined1 *)(iVar6 + 0x1d) = uVar2;
  *(undefined2 *)(iVar6 + 0x36) = 0x301;
  func_0x000fe4d0(iVar6,1,3,0);
  *(undefined1 *)(iVar6 + 0x26) = 0;
  *(undefined1 *)(iVar6 + 0x3d) = 4;
  *(undefined1 *)(iVar6 + 0x1c) = 0;
  *(undefined1 *)(iVar6 + 0x12) = *(undefined1 *)(iVar4 + 0xe);
  *(undefined1 *)(iVar6 + 0x13) = *(undefined1 *)(iVar4 + 0xf);
  *(undefined1 *)(iVar6 + 0x14) = *(undefined1 *)(iVar4 + 0x10);
  *(undefined1 *)(iVar6 + 0x15) = *(undefined1 *)(iVar4 + 0x11);
  *(undefined1 *)(iVar6 + 0x16) = *(undefined1 *)(iVar4 + 0x12);
  uVar1 = *(undefined1 *)(iVar4 + 0x13);
  *(undefined1 *)(iVar6 + 0x84) = 4;
  *(undefined1 *)(iVar6 + 0x17) = uVar1;
  *(undefined1 *)(iVar6 + 0x23) = 0;
  *(byte *)(iVar6 + 0x44) = *(byte *)(iVar6 + 0x44) & 0x6f;
  *(undefined1 *)(iVar6 + 0x28) = 1;
  *(undefined1 *)(iVar6 + 0x27) = 0;
  *(byte *)(iVar6 + 0x40) = *(byte *)(iVar6 + 0x40) & 0xbf;
  pbVar8 = (byte *)FUN_00094728(pbVar5[2],uVar3);
  if (pbVar8 == (byte *)0x0) {
    uVar9 = 0x30c;
    uVar7 = _DAT_000985d4 | (*pbVar5 & 0xf) << 0x18;
LAB_00098436:
    FUN_00041f90(uVar7,uVar9,uVar3);
    func_0x00093aac(uVar3);
    uVar9 = 0x5e1;
    bVar14 = *pbVar5;
    uVar7 = _DAT_000985d0;
LAB_0009844e:
    FUN_00042c28(uVar7 | (bVar14 & 0xf) << 0x18,uVar9);
    FUN_00042c28(_DAT_000985cc | (*pbVar5 & 0xf) << 0x18,0x665);
    return 0x8b2d;
  }
  pbVar18 = pbVar5 + 0x400;
  uVar9 = FUN_000fdf8e(pbVar18);
  uVar12 = (uint)pbVar8[0x17] +
           (uint)pbVar8[0x15] + (uint)pbVar8[0x12] + (uint)pbVar8[0x13] + (uint)pbVar8[0x14] +
           (uint)pbVar8[0x16] & 0xf;
  *(short *)(pbVar8 + 0x10) = (short)uVar12;
  uVar7 = _DAT_000985d8;
  for (pbVar11 = *(byte **)(pbVar5 + 0x17c); pbVar5 + 0x17c != pbVar11; pbVar11 = *(byte **)pbVar11)
  {
    if (pbVar8 == pbVar11) {
      FUN_00042c28(_DAT_000985d8,0x2d3);
      FUN_000fdf50(pbVar18,uVar9);
      uVar9 = 0x315;
      uVar7 = (*pbVar5 & 0xf) << 0x18 | uVar7;
      goto LAB_00098436;
    }
  }
  iVar19 = *(int *)(pbVar5 + uVar12 * 8 + 0xfc);
  *(byte **)(iVar19 + 4) = pbVar8 + 8;
  *(int *)(pbVar8 + 8) = iVar19;
  *(byte **)(pbVar8 + 0xc) = pbVar5 + uVar12 * 8 + 0xfc;
  *(byte **)(pbVar5 + uVar12 * 8 + 0xfc) = pbVar8 + 8;
  iVar19 = *(int *)(pbVar5 + 0x17c);
  *(byte **)(iVar19 + 4) = pbVar8;
  *(int *)pbVar8 = iVar19;
  *(byte **)(pbVar8 + 4) = pbVar5 + 0x17c;
  *(byte **)(pbVar5 + 0x17c) = pbVar8;
  pbVar5[0xf1] = pbVar8[0x12];
  pbVar5[0xf2] = pbVar8[0x13];
  pbVar5[0xf3] = pbVar8[0x14];
  pbVar5[0xf4] = pbVar8[0x15];
  pbVar5[0xf5] = pbVar8[0x16];
  bVar14 = pbVar8[0x17];
  *(undefined2 *)(pbVar5 + 0xf8) = uVar3;
  pbVar5[0xf6] = bVar14;
  if (pbVar5[4] == 1) {
    *(undefined2 *)(pbVar5 + 0x3e2) = uVar3;
  }
  FUN_000fdf50(pbVar18,uVar9);
  if (pbVar5[4] == 2) {
    FUN_000c1e0c(&uStack_48,8,0);
    FUN_000c1e44(&uStack_48,6,pbVar8 + 0x12);
    uStack_42 = CONCAT11(uStack_42._1_1_ | 2,1);
    iVar19 = func_0x000fe070(pbVar5,&uStack_48);
    if (iVar19 != 0) {
      FUN_00042c28(_DAT_000985d4,0x2f0);
    }
  }
  *(short *)(pbVar5 + 0x4a8) = *(short *)(pbVar5 + 0x4a8) + 1;
  if (pbVar5[4] == 1) {
    *(undefined2 *)(pbVar5 + 0x3e2) = uVar3;
    FUN_000c1e0c(pbVar5 + 0x14,0x20,0);
    pbVar5[0x1f] = 0x12;
  }
  FUN_000c1e0c(iVar15 + 0x1824,0x30,0);
  iVar19 = func_0x00097ca8(iVar6);
  if (iVar19 != 0) {
    bVar14 = *pbVar5;
    uVar9 = 0x5f9;
    uVar7 = _DAT_000985cc;
    goto LAB_0009844e;
  }
  FUN_000a3e64(iVar6 + 0x202,(int)*(char *)(iVar4 + 0xb0));
  FUN_00095324(pbVar5);
  if ((-1 < (int)((uint)*(byte *)(iVar15 + 0x15b0) << 0x1f)) &&
     ((int)((uint)pbVar5[0x18d] << 0x1c) < 0)) {
    FUN_000bc6d8(iVar15 + 0x1580,_DAT_00098920,30000,iVar15,1);
  }
  *(undefined2 *)(iVar6 + 0x22e) = 0xffff;
  *(undefined2 *)(iVar6 + 0x22c) = 0xffff;
  *(undefined2 *)(iVar6 + 0x230) = 0xffff;
  *(undefined2 *)(iVar6 + 0x232) = 0xffff;
  FUN_000c1e0c(iVar6 + 0x234,0xc,0);
  pbVar5[0x52a] = 10;
  pbVar5[0x52b] = 10;
  iVar19 = *(int *)(pbVar5 + 0x4b8);
  iVar15 = FUN_000fe558(0);
  if (0x7f < *(ushort *)(iVar15 + 0x10a)) {
    FUN_00042c28(_DAT_00098924 | (*(byte *)(iVar6 + 0x1d) & 0xf) << 0x18,0x5bc);
    func_0x00093aac(uVar10);
    iVar15 = 0x3ea;
    goto LAB_0009866e;
  }
  bVar14 = *(byte *)(iVar6 + 0x204) & 2;
  if ((*(byte *)(iVar6 + 0x204) & 2) != 0) {
LAB_000988fa:
    iVar13 = *(int *)(pbVar5 + 0x4b8);
    iVar15 = FUN_000fddd8(0);
    iVar19 = FUN_000fe558(0);
    if ((iVar15 != 0) && (iVar19 != 0)) {
      uVar3 = *(undefined2 *)(iVar4 + 0xc);
      FUN_000b1eb8(*(undefined2 *)(iVar6 + 0x18),0);
      FUN_0008d19c(*(undefined1 *)(iVar13 + 0xd6c));
      *(short *)(iVar19 + 0x108) = *(short *)(iVar19 + 0x108) + 1;
      FUN_00041f90(_DAT_00098ba0,0x10d);
      if (*(short *)(iVar19 + 0x108) == -1) {
        FUN_00042c28(_DAT_00098ba4,0x10f);
      }
      *(short *)(iVar13 + 0x16) = *(short *)(iVar13 + 0x16) + 1;
      FUN_00041f90(_DAT_00098ba8,0x121);
      if (*(short *)(iVar13 + 0x16) == -1) {
        FUN_00042c28(_DAT_00098bac,0x123);
      }
      *(undefined4 *)(iVar6 + 0x308) = 0;
      *(undefined2 *)(iVar6 + 0x290) = 1;
      if ((pbVar5[4] == 1) && (pbVar5[0x534] == 0)) {
        FUN_000bcd1c(pbVar5);
      }
      uVar7 = _DAT_00098bb0;
      FUN_00041c70((*pbVar5 & 0xf) << 0x18 | _DAT_00098bb0,0x598,uVar3,
                   (uint)*(byte *)(iVar4 + 0xf) * 0x10000 + (uint)*(byte *)(iVar4 + 0xe) * 0x1000000
                   + (uint)*(byte *)(iVar4 + 0x10) * 0x100 + (uint)*(byte *)(iVar4 + 0x11),
                   *(undefined2 *)(pbVar5 + 0x4a8),*(undefined2 *)(iVar19 + 0x108));
      FUN_00041c70((*pbVar5 & 0xf) << 0x18 | uVar7,0x59c,*(undefined1 *)(iVar15 + 1),
                   *(undefined1 *)(iVar6 + 0x3a),*(undefined2 *)(iVar6 + 0x18),pbVar5[5]);
      *(byte *)(iVar6 + 0x48) = *(byte *)(iVar6 + 0x48) & 0xef;
      func_0x0004efd0(iVar6);
      FUN_0004c95c(*(undefined1 *)(iVar13 + 0xd6d),4);
      FUN_0004bdce(iVar13,0);
      return 0;
    }
    uVar9 = 0x573;
    uVar7 = _DAT_00098934;
LAB_0009833a:
    FUN_00042c28(uVar7,uVar9);
    return 100;
  }
  pbVar8 = (byte *)FUN_000fe578(bVar14,*(undefined1 *)(iVar6 + 0x1d));
  if (pbVar8 == (byte *)0x0) {
    uVar9 = 0x3d1;
    bVar14 = *(byte *)(iVar6 + 0x1d);
LAB_000986a8:
    uVar7 = _DAT_00098928;
LAB_000986aa:
    FUN_00042c28(uVar7 | (bVar14 & 0xf) << 0x18,uVar9);
    iVar15 = 100;
  }
  else {
    iVar15 = FUN_000fe558(bVar14);
    if (iVar15 == 0) {
      bVar14 = *(byte *)(iVar6 + 0x1d);
      uVar9 = 0x3d7;
      goto LAB_000986a8;
    }
    if (*(ushort *)(iVar15 + 0x10a) < 0x80) {
      if (iVar19 != 0) {
        uVar7 = *(byte *)(iVar6 + 0x204) | 2;
        *(char *)(iVar6 + 0x204) = (char)uVar7;
        if (-1 < (int)(uVar7 << 0x1b)) {
          func_0x000b7688(iVar6);
        }
        *(short *)(iVar15 + 0x10a) = *(short *)(iVar15 + 0x10a) + 1;
        if ((*(char *)(iVar19 + 0x5e) == '\0') || (pbVar8[0x3e9] != 2)) {
          FUN_000c1e0c(&uStack_48,0x16,0);
          FUN_000c1e0c(&uStack_58,0xc,0);
          uStack_48 = *(undefined1 *)(iVar6 + 0x12);
          uStack_47 = *(undefined1 *)(iVar6 + 0x13);
          uStack_46 = *(ushort *)(iVar6 + 0x14);
          bStack_44 = *(byte *)(iVar6 + 0x16);
          bStack_43 = *(byte *)(iVar6 + 0x17);
          uStack_42 = *(ushort *)(iVar6 + 0x18);
          uStack_40 = 0;
          iVar15 = *(int *)(pbVar8 + 0x4b0);
          if (iVar15 == 0) {
            uVar9 = 0x220;
            uVar7 = _DAT_00098b94;
            goto LAB_000987da;
          }
          uStack_3f = *(undefined1 *)(iVar15 + 1);
          uStack_3e = 0;
          uVar7 = 0;
          if (pbVar8[4] == 2) {
            uStack_3c = 2;
          }
          else {
            uStack_3c = 1;
          }
          bStack_3b = 1;
          bStack_39 = 0;
          bStack_3a = pbVar8[4] != 2;
          bStack_38 = 0;
          cStack_37 = '\0';
          uVar12 = (uint)(byte)(*(char *)(iVar6 + 0x310) - 1);
          if (uVar12 < 0xd) {
            cStack_36 = *(char *)(_DAT_00098b98 + uVar12);
          }
          else {
            cStack_36 = '\x03';
          }
          uStack_35 = *(undefined1 *)(*(int *)(pbVar8 + 0x4ac) + 2);
          uStack_34 = *(ushort *)(iVar6 + 0x1a);
          func_0x000f4744(iVar15,&uStack_48);
          uStack_58 = *(undefined2 *)(iVar6 + 0x18);
          do {
            puStack_50 = (undefined1 *)CONCAT31(puStack_50._1_3_,(char)uVar7);
            uVar12 = uVar7 & 0xffff;
            uVar7 = uVar7 + 1;
            func_0x000b2a34(*(undefined4 *)(pbVar8 + 0x4b0),uStack_58,uVar12,uStack_52,uStack_56);
          } while (uVar7 != 8);
        }
        else {
          puVar16 = *(undefined1 **)(pbVar8 + 400);
          FUN_000c1e0c(&uStack_48,0x16,0);
          iVar15 = _DAT_00098938;
          uStack_48 = *puVar16;
          uStack_47 = puVar16[1];
          uStack_46 = *(ushort *)(puVar16 + 2);
          bStack_44 = puVar16[4];
          bStack_43 = puVar16[5];
          uStack_42 = *(ushort *)(pbVar8 + 0x522);
          uVar7 = (uint)uStack_42;
          uStack_40 = 1;
          bStack_3a = pbVar8[4] != 2;
          if (*(int *)(pbVar8 + 0x4b0) == 0) {
            FUN_00042c28(_DAT_00098928,0x289);
          }
          else {
            uStack_3f = *(undefined1 *)(*(int *)(pbVar8 + 0x4b0) + 1);
            iVar13 = uVar7 * 0x50 + _DAT_00098938;
            FUN_000c1e0c(iVar13,0x50,0);
            *(uint *)(uVar7 * 0x50 + iVar15) =
                 (uint)bStack_43 |
                 ((uint)bStack_44 | ((uStack_46 & 0xff) << 8 | (uint)(uStack_46 >> 8)) << 8) << 8;
            *(undefined1 *)(iVar13 + 6) = (undefined1)uStack_3e;
            *(ushort *)(iVar13 + 4) = CONCAT11(uStack_48,uStack_47);
            *(undefined1 *)(iVar13 + 7) = uStack_3e._1_1_;
            *(ushort *)(iVar13 + 8) = *(ushort *)(iVar13 + 8) & 0xf800 | (ushort)(uStack_34 & 0x7ff)
            ;
            *(byte *)(iVar13 + 9) =
                 (byte)((uStack_34 & 0x7ff) >> 8) | (bStack_3b & 1) << 3 | (bStack_3a & 1) << 4 |
                 (bStack_39 & 1) << 5 | (bStack_38 & 1) << 6 | cStack_37 << 7;
            *(byte *)(iVar13 + 10) = *(byte *)(iVar13 + 10) & 0xf | cStack_36 << 4;
            *(undefined1 *)(iVar13 + 0xb) = uStack_35;
          }
          iVar15 = *(int *)(pbVar8 + 0x4b0);
          if (iVar15 == 0) {
            uVar9 = 0x2a8;
            uVar7 = _DAT_00098930 | (*pbVar8 & 0xf) << 0x18;
LAB_000987da:
            FUN_00042c28(uVar7,uVar9);
          }
          else {
            uVar7 = 0;
            uVar3 = *(undefined2 *)(pbVar8 + 0x522);
            do {
              uVar12 = uVar7 & 0xffff;
              uVar7 = uVar7 + 1;
              func_0x000b2a34(iVar15,uVar3,uVar12,0,0);
            } while (uVar7 != 8);
          }
        }
        FUN_001031a4(&uStack_48,0,0x20);
        if (((-1 < (int)((uint)*(byte *)(*(int *)(pbVar8 + 400) + 100) << 0x1e)) &&
            (iVar15 = FUN_000fff6c(pbVar8), iVar15 == 1)) || (*(char *)(iVar6 + 0x310) == '\x03'))
        goto LAB_000988fa;
        bVar17 = 0;
        bVar14 = pbVar8[4];
        do {
          if (*(byte *)(iVar6 + 0x25d) < bVar17) goto LAB_000988fa;
          uStack_58 = CONCAT11(1,bVar17);
          uStack_53 = 1;
          uStack_52 = CONCAT11(uStack_52._1_1_,bVar14 != 2);
          uStack_56 = *(undefined2 *)(iVar6 + 0x18);
          uStack_54 = *(undefined1 *)(iVar6 + 0x310);
          puStack_50 = &uStack_48;
          pbStack_4c = &bStack_38;
          iVar15 = func_0x000a43e8(iVar19,pbVar8,&uStack_58);
          bVar17 = bVar17 + 1;
        } while (iVar15 == 0);
        FUN_00041f90(_DAT_00098b9c | (*pbVar8 & 0xf) << 0x18,0x3f9,iVar15);
        goto LAB_000986ee;
      }
      bVar14 = *(byte *)(iVar6 + 0x1d);
      uVar9 = 0x3e2;
      uVar7 = _DAT_0009892c;
      goto LAB_000986aa;
    }
    FUN_00042c28(_DAT_0009892c | (*(byte *)(iVar6 + 0x1d) & 0xf) << 0x18,0x3dd);
    iVar15 = 0x8b2d;
  }
LAB_000986ee:
  FUN_00042c28(_DAT_00098924 | (*pbVar5 & 0xf) << 0x18,0x5c3);
  func_0x00093aac(uVar10);
LAB_0009866e:
  FUN_00042c28(_DAT_00098924 | (*pbVar5 & 0xf) << 0x18,0x66c);
  return iVar15;
}



/* ===== FUN_00096224 @ 00096224  g0-id08 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00096224(void)

{
  int iVar1;
  byte *pbVar2;
  uint uVar3;
  int iVar4;
  byte bVar5;
  undefined4 uVar6;
  uint uVar7;
  uint uVar8;
  int iVar9;
  int iVar10;
  undefined4 uStack_24;
  undefined1 auStack_20 [4];
  undefined4 uStack_1c;
  
  iVar1 = FUN_000409ea();
  pbVar2 = (byte *)FUN_000961ae(*(undefined1 *)(iVar1 + 3));
  if (pbVar2 == (byte *)0x0) {
    uVar6 = 0x776;
    uVar7 = (uint)*(byte *)(iVar1 + 3);
    uVar3 = _DAT_00096418;
    uVar8 = uVar7;
  }
  else {
    iVar10 = *(int *)(pbVar2 + 0x4b8);
    if (iVar10 == 0) {
      FUN_00042c28(_DAT_00096418 | (*(byte *)(iVar1 + 3) & 0xf) << 0x18,0x77c);
      return 100;
    }
    iVar4 = FUN_000d6a1e(*(undefined2 *)(iVar1 + 0xc));
    if (iVar4 != 0) {
      *(undefined2 *)(pbVar2 + 0x3e0) = *(undefined2 *)(iVar1 + 0x14);
      func_0x000f4eb0(*(undefined4 *)(pbVar2 + 0x4b0),*(undefined2 *)(iVar1 + 0x14),
                      *(undefined1 *)(*(int *)(pbVar2 + 0x4ac) + 2));
      *(undefined2 *)(iVar4 + 0x18) = *(undefined2 *)(iVar1 + 0xc);
      FUN_000fe450(iVar4,iVar1 + 0x34);
      FUN_000fe48c(iVar4,iVar1 + 0x1c);
      if (*(char *)(iVar4 + 0x3e) == '\x01') {
        *(undefined1 *)(iVar4 + 0x3a) = *(undefined1 *)(iVar1 + 0xb1);
        *(undefined1 *)(iVar4 + 0x3b) = *(undefined1 *)(iVar1 + 0xb1);
        *(undefined1 *)(iVar4 + 0x3c) = *(undefined1 *)(iVar1 + 0xb1);
        *(byte *)(iVar4 + 0x9d) = *(byte *)(iVar4 + 0x9d) | 0x20;
      }
      FUN_000fe504(iVar4,iVar1 + 0x60);
      bVar5 = *(byte *)(iVar4 + 0x96) & 1;
      if ((*(byte *)(iVar4 + 0x96) & 1) != 0) {
        bVar5 = 1;
      }
      *(byte *)(*_DAT_00096420 + 0x51) = bVar5;
      func_0x0004d710(pbVar2);
      func_0x001015e0(pbVar2,iVar4);
      if (pbVar2[4] == 1) {
        if (*(int *)(iVar10 + 0x1a00) != 0) {
          if ((*(char *)(iVar4 + 0x90) == '\x01') || (*(char *)(iVar4 + 0x52) == '\x01')) {
            *(char *)(iVar10 + 0xec1) = *(char *)(iVar10 + 0xec1) + '\x01';
          }
          FUN_00041cde((*pbVar2 & 0xf) << 0x18 | _DAT_00096424,0x4c8,pbVar2[4],
                       *(undefined1 *)(iVar10 + 0xd6d),*(undefined1 *)(iVar10 + 0xec1));
        }
        func_0x000947e4(pbVar2);
        iVar9 = *(int *)(pbVar2 + 0x4b0);
        if ((*(char *)(iVar9 + 0x118) != '\x01') && (*(char *)(iVar9 + 0x11d) != '\0')) {
          if (*(char *)(iVar4 + 0x94) == '\x01') {
            uVar8 = 100;
          }
          else {
            uVar8 = 0x3e;
          }
          *(uint *)(*(int *)(iVar9 + 0x2a0) + 0x8ec) =
               *(uint *)(*(int *)(iVar9 + 0x2a0) + 0x8ec) & 0xffff0000 | uVar8;
        }
      }
      iVar10 = func_0x000b7758(iVar10,pbVar2,iVar4,iVar1 + 0xc);
      if (iVar10 != 0) {
        FUN_00041f90(_DAT_0009641c | (*(byte *)(iVar1 + 3) & 0xf) << 0x18,0x79d,iVar10);
      }
      uStack_24 = 0;
      auStack_20 = (undefined1  [4])0x0;
      uStack_1c = 0;
      iVar1 = FUN_0009d4a0(*(undefined2 *)(iVar4 + 0x18),0,auStack_20);
      if (iVar1 != 0) {
        FUN_00041f90(_DAT_0009641c,0x710,*(undefined2 *)(iVar4 + 0x18));
        auStack_20[2] = 0;
      }
      uStack_24 = CONCAT22(*(undefined2 *)(iVar4 + 0x18),
                           CONCAT11(auStack_20[2],(undefined1)uStack_24));
      iVar1 = FUN_00085914(pbVar2,0x7f3,4,&uStack_24,0,0);
      if (iVar1 != 0) {
        FUN_00041f90(_DAT_0009641c,0x71d,iVar1);
      }
      return 0;
    }
    uVar8 = (uint)*(byte *)(iVar1 + 3);
    uVar7 = (uint)*(ushort *)(iVar1 + 0xc);
    uVar6 = 0x784;
    uVar3 = _DAT_0009641c;
  }
  FUN_00041f90(uVar3 | (uVar8 & 0xf) << 0x18,uVar6,uVar7);
  return 100;
}



/* ===== FUN_000974f8 @ 000974f8  g0-id09 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_000974f8(int param_1)

{
  ushort uVar1;
  ushort uVar2;
  int iVar3;
  byte *pbVar4;
  int iVar5;
  int iVar6;
  uint uVar7;
  int iVar8;
  byte *pbVar9;
  int iVar10;
  undefined4 uVar11;
  undefined4 uVar12;
  char cVar13;
  uint uVar14;
  int iVar15;
  int iVar16;
  uint uVar17;
  byte *pbVar18;
  int *piVar19;
  uint uVar20;
  byte bVar21;
  byte *pbStack_50;
  ushort uStack_32;
  undefined4 uStack_30;
  undefined2 uStack_2c;
  
  if (param_1 == 0) {
    FUN_00042c28(_DAT_0009766c,0x897);
    return 0x8b2d;
  }
  iVar3 = FUN_000409ea();
  uVar1 = *(ushort *)(iVar3 + 0xc);
  pbVar4 = (byte *)FUN_000961ae(*(undefined1 *)(iVar3 + 3));
  if ((pbVar4 == (byte *)0x0) || (iVar16 = *(int *)(pbVar4 + 0x4b8), iVar16 == 0)) {
    FUN_00042c28(_DAT_00097670 | (*(byte *)(iVar3 + 3) & 0xf) << 0x18,0x8a1);
    return 100;
  }
  uStack_32 = uVar1;
  if ((uVar1 == 0xfff) && (iVar5 = FUN_001028f4(pbVar4,iVar3 + 0xe,6,&uStack_32), iVar5 != 0)) {
    FUN_00041df4(_DAT_00097670 | (*pbVar4 & 0xf) << 0x18,0x7da,uStack_32,
                 (uint)*(byte *)(iVar3 + 0xf) * 0x10000 + (uint)*(byte *)(iVar3 + 0xe) * 0x1000000 +
                 (uint)*(byte *)(iVar3 + 0x10) * 0x100 + (uint)*(byte *)(iVar3 + 0x11));
    goto LAB_00097598;
  }
  iVar5 = FUN_000d6a1e(uStack_32);
  uVar20 = (uint)uStack_32;
  if (iVar5 == 0) {
    uVar11 = 0x7e1;
    bVar21 = *pbVar4;
    uVar14 = _DAT_00097674;
  }
  else {
    iVar6 = FUN_00094728(pbVar4[2],uVar20);
    if (iVar6 == 0) {
      uVar11 = 0x348;
      uVar7 = _DAT_00097678;
LAB_000975f2:
      uVar7 = uVar7 | (*pbVar4 & 0xf) << 0x18;
    }
    else {
      uVar14 = (uint)*(ushort *)(iVar6 + 0x10);
      if (0xf < uVar14) {
        uVar11 = 0x34f;
        uVar7 = _DAT_0009767c;
        uVar20 = uVar14;
        goto LAB_000975f2;
      }
      iVar15 = (uVar14 + 0x1f) * 8;
      pbVar9 = *(byte **)(pbVar4 + iVar15 + 4);
      pbVar18 = *(byte **)*(byte **)(pbVar4 + iVar15 + 4);
      while (uVar7 = (*pbVar4 & 0xf) << 0x18, pbVar4 + iVar15 + 4 != pbVar9) {
        if (pbVar9 == &SupervisorCall) {
          FUN_00041f90(_DAT_0009767c | uVar7,0x35a,uVar20);
        }
        else {
          iVar8 = FUN_000d3fdc(iVar6 + 0x12,pbVar9 + 10);
          uVar14 = _DAT_000979e8;
          if (iVar8 == 0) {
            FUN_00041f90(uVar7 | _DAT_000979e8,0x361,uVar20);
            func_0x0004cdf0(iVar5);
            func_0x000a4780(pbVar4,iVar5,0);
            FUN_0009488c(iVar16,iVar5);
            uStack_2c = 0;
            uStack_30 = 0;
            piVar19 = (int *)*(int *)(iVar16 + 0xd78);
            goto LAB_000976d2;
          }
        }
        pbVar9 = pbVar18;
        pbVar18 = *(byte **)pbVar18;
      }
      uVar11 = 0x367;
      uVar7 = _DAT_00097678 | uVar7;
    }
    FUN_00041f90(uVar7,uVar11,uVar20);
    bVar21 = *pbVar4;
    uVar20 = (uint)uStack_32;
    uVar11 = 0x7e7;
    uVar14 = _DAT_00097670;
  }
  FUN_00041f90(uVar14 | (bVar21 & 0xf) << 0x18,uVar11,uVar20);
LAB_00097598:
  FUN_00041f90(_DAT_00097674 | (*pbVar4 & 0xf) << 0x18,0x8a7,uVar1);
  return 100;
LAB_000976d2:
  if (piVar19 == (int *)(iVar16 + 0xd78)) goto LAB_000976e8;
  if (piVar19 == (int *)0x0) {
    FUN_00041f90(_DAT_000979d4,0x654,1);
    goto LAB_000976e8;
  }
  iVar15 = *piVar19;
  iVar6 = FUN_00040cce(piVar19);
  bVar21 = *(byte *)(iVar6 + 4);
  uStack_30 = *(undefined4 *)(iVar6 + 4);
  uStack_2c = *(undefined2 *)(iVar6 + 8);
  iVar6 = FUN_001035a8(&uStack_30,iVar5 + 0x12,6);
  if ((iVar6 == 0) && ((bVar21 & 1) == 0)) {
    FUN_000b7414(piVar19,iVar16 + 0xd78);
    FUN_00041f90(_DAT_000979e0,0x660,piVar19);
    FUN_000beff8(piVar19);
  }
  piVar19 = (int *)iVar15;
  goto LAB_000976d2;
LAB_000976e8:
  *(undefined2 *)(iVar16 + 0x1760) = 1;
  *(undefined1 *)(iVar16 + 0x1762) = 0;
  if ((pbVar4[0x45e] != 0) && ((pbVar4[0x466] & 3) == 3)) {
    FUN_000f586c(*(undefined4 *)(pbVar4 + 0x4ac));
  }
  if ((int)((uint)*(byte *)(iVar5 + 0x2c8) << 0x1f) < 0) {
    FUN_000c5360(iVar5 + 0x298);
  }
  if ((int)((uint)pbVar4[0xa00] << 0x1f) < 0) {
    FUN_000c5360(pbVar4 + 0x9d0);
  }
  if ((pbVar4[4] == 1) && (pbVar4[0x534] == 0)) {
    FUN_000bcd1c(pbVar4,4);
    func_0x000b2288(pbVar4);
    if (pbVar4[0x534] == 0) {
      func_0x00094550(pbVar4);
    }
    pbVar4[0x3e0] = 0;
    pbVar4[0x3e1] = 0;
    func_0x000f4eb0(*(undefined4 *)(pbVar4 + 0x4b0),0,*(undefined1 *)(*(int *)(pbVar4 + 0x4ac) + 2))
    ;
    FUN_0004e4dc(pbVar4,0x10,0,0);
    func_0x000a4cf8(pbVar4);
    FUN_00096534(pbVar4,0);
  }
  if ((((pbVar4[4] == 2) &&
       (FUN_000a48ac(pbVar4,iVar5,0), (int)((uint)*(byte *)(iVar5 + 0x204) << 0x1f) < 0)) &&
      (bVar21 = pbVar4[0x4f6], pbVar4[0x4f6] = bVar21 - 1, (byte)(bVar21 - 1) == 0)) &&
     (iVar6 = FUN_000d6a1e(*(undefined2 *)(pbVar4 + 0xacc)), iVar6 != 0)) {
    FUN_000946b4();
  }
  iVar6 = (uint)*(ushort *)(iVar5 + 0x18) * 0x50 + _DAT_000979d8;
  *(byte *)(iVar6 + 9) = *(byte *)(iVar6 + 9) & 0x7f;
  if ((int)((uint)*(byte *)(iVar5 + 0x204) << 0x1e) < 0) {
    pbVar9 = (byte *)FUN_000961ae(*(undefined1 *)(iVar5 + 0x1d));
    uVar20 = _DAT_000979ec;
    if (pbVar9 == (byte *)0x0) {
      FUN_00041df4(_DAT_000979dc | (*(byte *)(iVar5 + 0x1d) & 0xf) << 0x18,0x380,
                   *(undefined2 *)(iVar5 + 0x18),
                   (uint)*(byte *)(iVar5 + 0x13) * 0x10000 +
                   (uint)*(byte *)(iVar5 + 0x12) * 0x1000000 + (uint)*(byte *)(iVar5 + 0x14) * 0x100
                   + (uint)*(byte *)(iVar5 + 0x15));
    }
    else {
      FUN_00041f90((*pbVar9 & 0xf) << 0x18 | _DAT_000979ec,0x385,*(undefined2 *)(iVar5 + 0x18));
      uVar7 = _DAT_000979e4;
      if (*(byte *)(iVar5 + 0x310) < 0xb) {
        uVar17 = 1 << (uint)*(byte *)(iVar5 + 0x310);
        if ((uVar17 & 0x7f7) == 0) {
          if (-1 < (int)(uVar17 << 0x1c)) goto LAB_000979bc;
        }
        else {
          for (bVar21 = 0; bVar21 <= *(byte *)(iVar5 + 0x25d); bVar21 = bVar21 + 1) {
            iVar6 = FUN_000a4136(pbVar9,bVar21,1,*(undefined2 *)(iVar5 + 0x18),
                                 *(undefined1 *)(iVar5 + 0x310));
            if (iVar6 != 0) {
              FUN_00041cde((*pbVar9 & 0xf) << 0x18 | uVar7,0x427,iVar6,bVar21,
                           *(undefined2 *)(iVar5 + 0x18));
            }
          }
        }
      }
      else {
LAB_000979bc:
        FUN_00041f90(_DAT_000979e4 | (*pbVar9 & 0xf) << 0x18,0x42f);
      }
      iVar6 = FUN_0009d188(*(undefined1 *)(iVar5 + 0x1d));
      if (iVar6 == 0) {
        uVar11 = 0x392;
        uVar20 = (*(byte *)(iVar5 + 0x1d) & 0xf) << 0x18 | uVar20;
      }
      else {
        if ((*(char *)(iVar6 + 0x5e) == '\0') || (pbVar9[0x3e9] != 2)) {
          func_0x000c0488(iVar5 + 0x12,pbVar9,iVar5);
        }
        else {
          func_0x0009466c(pbVar9);
          func_0x00094624(pbVar9);
        }
        *(byte *)(iVar5 + 0x204) = *(byte *)(iVar5 + 0x204) & 0xfd;
        func_0x000b7688(iVar5);
        iVar6 = FUN_000fe558(0);
        if (iVar6 == 0) {
          uVar11 = 0x3af;
          uVar20 = _DAT_00097c84 | (*(byte *)(iVar5 + 0x1d) & 0xf) << 0x18;
        }
        else {
          if (*(short *)(iVar6 + 0x10a) != 0) {
            *(short *)(iVar6 + 0x10a) = *(short *)(iVar6 + 0x10a) + -1;
            goto LAB_00097812;
          }
          uVar11 = 0x132;
          uVar20 = _DAT_00097c88;
        }
      }
      FUN_00042c28(uVar20,uVar11);
    }
  }
LAB_00097812:
  func_0x000b76dc(pbVar4,iVar5);
  if ((pbVar4[4] == 1) && ((*(char *)(iVar16 + 0x5e) == '\0' || (pbVar4[0x3e9] == 1)))) {
    func_0x00093a40(pbVar4);
  }
  uVar2 = *(ushort *)(iVar5 + 0x18);
  uVar20 = (uint)uVar2;
  *(byte *)(iVar5 + 0x56) = *(byte *)(iVar5 + 0x56) & 0xf3;
  uStack_30 = 0;
  iVar5 = *(int *)(pbVar4 + 0x4b8);
  pbVar9 = pbVar4 + 0x400;
  uVar11 = FUN_000fdf8e(pbVar9);
  if (*(ushort *)(pbVar4 + 0xf8) == uVar20) {
    pbVar4[0xf1] = 0;
    pbVar4[0xf2] = 0;
    pbVar4[0xf3] = 0;
    pbVar4[0xf4] = 0;
    pbVar4[0xf5] = 0;
    pbVar4[0xf6] = 0;
    pbVar4[0xf8] = 0xff;
    pbVar4[0xf9] = 0xf;
  }
  iVar6 = FUN_00094728(pbVar4[2],uVar20);
  if (iVar6 == 0) {
    uVar12 = 0x3b5;
    uVar17 = (*pbVar4 & 0xf) << 0x18;
    uVar7 = uVar20;
LAB_000978a2:
    FUN_00041f90(uVar17 | uVar14,uVar12,uVar7);
    FUN_000fdf50(pbVar9,uVar11);
LAB_000978b0:
    FUN_00042c28(_DAT_000979dc,0x6b8);
  }
  else {
    uVar7 = (uint)*(ushort *)(iVar6 + 0x10);
    *(undefined1 *)(iVar6 + 0x3d) = 4;
    if (0xf < uVar7) {
      uVar12 = 0x3bf;
      uVar14 = (*pbVar4 & 0xf) << 0x18;
      uVar17 = _DAT_00097c8c;
      goto LAB_000978a2;
    }
    cVar13 = '\0';
    iVar15 = 0x8b2d;
    iVar8 = (uVar7 + 0x1f) * 8;
    pbVar18 = *(byte **)(pbVar4 + iVar8 + 4);
    pbStack_50 = *(byte **)*(byte **)(pbVar4 + iVar8 + 4);
    while (pbVar4 + iVar8 + 4 != pbVar18) {
      if (pbVar18 == &SupervisorCall) {
        FUN_00041f90((*pbVar4 & 0xf) << 0x18 | 0x10020014,0x378,uVar20);
      }
      else {
        if ((int)((uint)pbVar18[0x7a] << 0x1a) < 0) {
          cVar13 = cVar13 + '\x01';
        }
        iVar10 = FUN_000d3fdc(iVar6 + 0x12,pbVar18 + 10);
        if (iVar10 == 0) {
          FUN_000fdfd0(pbVar18);
          FUN_000fdfd0(iVar6);
          FUN_000fdfd0(iVar6 + 8);
          *(undefined2 *)(iVar6 + 0x10) = 0xffff;
          *(ushort *)(iVar6 + 0x18) = uVar2;
          *(undefined1 *)(iVar6 + 0x1c) = 0;
          FUN_000c1e0c(iVar6 + 0x12,6,0);
          *(undefined1 *)(iVar6 + 0x1e) = 0xff;
          *(undefined1 *)(iVar6 + 0x1d) = 0xff;
          *(undefined1 *)(iVar6 + 0x3d) = 4;
          iVar15 = 0;
        }
      }
      pbVar18 = pbStack_50;
      pbStack_50 = *(byte **)pbStack_50;
    }
    FUN_000fdf50(pbVar9,uVar11);
    if (cVar13 == '\0') {
      pbVar4[0x18c] = pbVar4[0x18c] & 0xfd;
    }
    if (iVar15 != 0) {
      FUN_00041f90((*pbVar4 & 0xf) << 0x18 | uVar14,0x3d3,uVar20);
      goto LAB_000978b0;
    }
    if (pbVar4[4] == 1) {
      pbVar4[0x3e2] = 0xff;
      pbVar4[0x3e3] = 0xf;
    }
  }
  if (*(short *)(pbVar4 + 0x4a8) != 0) {
    *(short *)(pbVar4 + 0x4a8) = *(short *)(pbVar4 + 0x4a8) + -1;
  }
  iVar6 = FUN_000fe558(0);
  if (iVar6 == 0) {
    FUN_00042c28(_DAT_00097c84 | (*pbVar4 & 0xf) << 0x18,0x6c0);
    goto LAB_00097afe;
  }
  func_0x00093aac(uVar20);
  FUN_00041f90(_DAT_00097c94,0x11a,*(undefined2 *)(iVar6 + 0x108));
  if (*(short *)(iVar6 + 0x108) == 0) {
    FUN_00042c28(_DAT_00097c88,0x11c);
  }
  else {
    *(short *)(iVar6 + 0x108) = *(short *)(iVar6 + 0x108) + -1;
  }
  if (iVar5 == 0) {
    uVar11 = 0x12a;
LAB_00097c14:
    FUN_00042c28(_DAT_00097c98,uVar11);
  }
  else {
    FUN_00041f90(_DAT_00097ca4,0x12e,*(undefined2 *)(iVar5 + 0x16));
    if (*(short *)(iVar5 + 0x16) == 0) {
      uVar11 = 0x130;
      goto LAB_00097c14;
    }
    *(short *)(iVar5 + 0x16) = *(short *)(iVar5 + 0x16) + -1;
  }
  if (*(short *)(pbVar4 + 0x4a8) == 0) {
    if (*(code **)(_DAT_00097c9c + 0x188) == (code *)0x0) {
      FUN_00042c28(_DAT_00097ca0,0x7a6);
    }
    else {
      (**(code **)(_DAT_00097c9c + 0x188))(pbVar4);
    }
  }
  if (pbVar4[4] == 1) {
    pbVar4[0x3e2] = 0xff;
    pbVar4[0x3e3] = 0xf;
    func_0x0008e51a(pbVar4);
    func_0x0008cef8(pbVar4,0,&uStack_30);
  }
LAB_00097afe:
  func_0x000b2660(pbVar4);
  FUN_0004d90c(iVar16);
  FUN_00041c70(_DAT_00097c90 | (*pbVar4 & 0xf) << 0x18,0x8b0,uVar1,*(undefined2 *)(pbVar4 + 0x4a8),
               *(undefined2 *)(iVar16 + 0x16),
               (uint)*(byte *)(iVar3 + 0xf) * 0x10000 + (uint)*(byte *)(iVar3 + 0xe) * 0x1000000 +
               (uint)*(byte *)(iVar3 + 0x10) * 0x100 + (uint)*(byte *)(iVar3 + 0x11));
  return 0;
}



/* ===== FUN_0005ff64 @ 0005ff64  g0-id0A-BA-relay ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0005ff64(int param_1)

{
  byte bVar1;
  ushort uVar2;
  char cVar3;
  int iVar4;
  byte *pbVar5;
  uint uVar6;
  int iVar7;
  undefined4 uVar8;
  short sVar9;
  int iVar10;
  uint uVar11;
  int iVar12;
  uint uVar13;
  int iVar14;
  undefined1 uStack_30;
  byte bStack_2f;
  undefined2 uStack_2e;
  undefined2 uStack_2c;
  undefined1 uStack_2a;
  
  if (param_1 == 0) {
    FUN_00042c28(_DAT_000601ec,0x987);
    return 100;
  }
  iVar4 = FUN_000409ea();
  pbVar5 = (byte *)FUN_000961ae(*(undefined1 *)(iVar4 + 3));
  if ((pbVar5 == (byte *)0x0) || (iVar10 = *(int *)(pbVar5 + 0x4b8), iVar10 == 0)) {
    FUN_00041f90(_DAT_000601ec,0x995,*(undefined1 *)(iVar4 + 3));
    return 100;
  }
  if (*(char *)(iVar4 + 0xc) != '\x03') {
    bVar1 = *(byte *)(iVar4 + 3);
    uVar8 = 0x9b3;
LAB_0005ffc4:
    FUN_00042c28(_DAT_000601f0 | (bVar1 & 0xf) << 0x18,uVar8);
    return 0;
  }
  if (*(char *)(iVar4 + 0xd) == '\x01') {
    iVar7 = FUN_000d6a1e(*(undefined2 *)(iVar4 + 0xe));
    uVar6 = DAT_000601f4;
    if (iVar7 != 0) {
      uVar11 = (uint)*(byte *)(iVar4 + 0x13);
      if (uVar11 < 8) {
        FUN_00041cde((*pbVar5 & 0xf) << 0x18 | DAT_000601f4,0x25f,uVar11,
                     *(undefined2 *)(iVar4 + 0xe),*(undefined1 *)(iVar4 + 0x15));
        if (*(char *)(iVar4 + 0x15) == '\0') {
          bVar1 = *(byte *)(iVar4 + 0x13);
          uVar13 = (uint)bVar1;
          iVar10 = uVar13 * 0x20;
          iVar14 = iVar10 + 0xec + iVar7;
          if ((*(short *)(iVar4 + 0x20) == *(short *)(iVar14 + 0x15)) ||
             (*(char *)(iVar7 + iVar10 + 0xfe) == '\0')) {
            iVar12 = iVar10 + iVar7;
            *(undefined2 *)(iVar12 + 0x104) = *(undefined2 *)(iVar4 + 0x1c);
            sVar9 = *(short *)(iVar4 + 0x18);
            if (sVar9 == 0) {
              sVar9 = 1;
            }
            *(short *)(iVar12 + 0x106) = sVar9;
            uVar2 = *(ushort *)(iVar7 + iVar10 + 0xfc);
            if ((uVar2 == 0) || (*(ushort *)(iVar4 + 0x18) < uVar2)) {
              *(ushort *)(iVar7 + iVar10 + 0xfc) = *(ushort *)(iVar4 + 0x18);
            }
            iVar10 = iVar10 + iVar7;
            *(undefined1 *)(iVar10 + 0x103) = *(undefined1 *)(iVar4 + 0x1e);
            *(undefined1 *)(iVar10 + 0xff) = 2;
            uStack_2e = *(undefined2 *)(iVar4 + 0x18);
            uStack_30 = 0;
            uStack_2a = 0;
            uStack_2c = *(undefined2 *)(iVar7 + 0x18);
            bStack_2f = bVar1;
            FUN_00041c70(DAT_000601f4,0x21d,*(undefined1 *)(iVar4 + 0x20),
                         *(undefined2 *)(iVar12 + 0x104),*(undefined1 *)(iVar4 + 0x21),
                         *(undefined2 *)(iVar10 + 0xfc));
            FUN_00041df4(DAT_000601f4,0x220,*(undefined1 *)(iVar10 + 0x103),
                         *(undefined2 *)(iVar12 + 0x106));
            iVar4 = FUN_00095188(pbVar5,&uStack_30);
            if (iVar4 == 0) {
              if (((uVar13 < 8) && ((int)((uint)*(byte *)(iVar7 + 0x32a) << 0x1e) < 0)) &&
                 (*(char *)(iVar10 + 0x103) != '\0')) {
                if (*(char *)(iVar7 + 0x94) == '\x01') {
                  uVar8 = 4;
                }
                else {
                  uVar8 = 8;
                }
                FUN_0008d024(iVar7,uVar13,uVar8);
              }
              FUN_000b764c(iVar7);
              FUN_000bcd54(*(undefined4 *)(pbVar5 + 0x4b8),iVar14);
              iVar7 = iVar7 + uVar11 * 0x20;
              FUN_00041df4((*pbVar5 & 0xf) << 0x18 | uVar6,0x269,*(undefined2 *)(iVar7 + 0x106),
                           *(undefined2 *)(iVar7 + 0xfc));
              return 0;
            }
            FUN_00041f90(DAT_000601f4,0x224,iVar4);
          }
          else {
            FUN_00041c70(DAT_000601f4,0x1f8,*(undefined1 *)(iVar10 + iVar7 + 0x101),
                         *(undefined1 *)(iVar4 + 0x20),*(undefined1 *)(iVar10 + iVar7 + 0x102),
                         *(undefined1 *)(iVar4 + 0x21));
          }
          FUN_000950c4(pbVar5,iVar7,uVar11,1,0x20);
          return 0;
        }
LAB_000601c2:
        FUN_0005fec0(iVar10,iVar7,uVar11);
        return 0;
      }
      uVar8 = 0x256;
      bVar1 = *(byte *)(iVar7 + 0x1d);
LAB_00060008:
      uVar6 = DAT_000601f8;
      goto LAB_0005ffe8;
    }
    uVar8 = 0x24e;
    bVar1 = *pbVar5;
    uVar2 = *(ushort *)(iVar4 + 0xe);
  }
  else {
    if (*(char *)(iVar4 + 0xd) != '\x02') {
      uVar8 = 0x9ac;
      bVar1 = *(byte *)(iVar4 + 3);
      goto LAB_0005ffc4;
    }
    uVar11 = (uint)*(byte *)(iVar4 + 0x13);
    cVar3 = *(char *)(iVar4 + 0x14);
    iVar7 = FUN_000d6a1e(*(undefined2 *)(iVar4 + 0xe));
    if (iVar7 != 0) {
      if (uVar11 < 8) {
        if (cVar3 != '\0') {
          FUN_0005ff06(iVar7,iVar7 + uVar11 * 0x20 + 0x108);
          return 0;
        }
        goto LAB_000601c2;
      }
      bVar1 = *(byte *)(iVar7 + 0x1d);
      uVar8 = 0x298;
      goto LAB_00060008;
    }
    bVar1 = *pbVar5;
    uVar2 = *(ushort *)(iVar4 + 0xe);
    uVar8 = 0x290;
  }
  uVar11 = (uint)uVar2;
  uVar6 = DAT_000601f4;
LAB_0005ffe8:
  FUN_00041f90(uVar6 | (bVar1 & 0xf) << 0x18,uVar8,uVar11);
  return 0;
}



/* ===== FUN_0005e2f4 @ 0005e2f4  g0-id0B-ampdu-start-end ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0005e2f4(int param_1,undefined4 param_2,undefined4 param_3,undefined4 param_4)

{
  byte bVar1;
  undefined4 uVar2;
  int iVar3;
  byte *pbVar4;
  int iVar5;
  
  if (param_1 == 0) {
    FUN_00042c28(_DAT_0005e398,0xb37,param_3,param_4,param_4);
    uVar2 = 100;
  }
  else {
    iVar3 = FUN_000409ea();
    iVar5 = iVar3 + 0xc;
    pbVar4 = (byte *)FUN_000961ae(*(undefined1 *)(iVar3 + 3));
    if (*(char *)(iVar3 + 0xc) == '\0') {
      FUN_00095188(pbVar4,iVar5);
    }
    else if (*(char *)(iVar3 + 0xc) == '\x01') {
      if ((pbVar4 == (byte *)0x0) || (iVar5 == 0)) {
        FUN_00041df4(_DAT_0005e3a0,0x397,pbVar4 == (byte *)0x0,iVar5 == 0);
      }
      else {
        bVar1 = *(byte *)(iVar3 + 0xd);
        iVar5 = FUN_000d6a1e(*(undefined2 *)(iVar3 + 0x10));
        if (iVar5 != 0) {
          *(undefined2 *)(iVar5 + (bVar1 + 8) * 0x20 + 6) = 0;
          *(undefined1 *)(iVar5 + (uint)bVar1 * 0x20 + 0xf1) = 0;
          return 0;
        }
        FUN_00041f90(_DAT_0005e3a4 | (*pbVar4 & 0xf) << 0x18,0x3a1,*(undefined2 *)(iVar3 + 0x10));
      }
    }
    else {
      FUN_00042c28(_DAT_0005e39c | (*(byte *)(iVar3 + 3) & 0xf) << 0x18,0xb50);
    }
    uVar2 = 0;
  }
  return uVar2;
}



/* ===== FUN_0006494c @ 0006494c  g0-id0C ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0006494c(int param_1)

{
  bool bVar1;
  bool bVar2;
  int *piVar3;
  int iVar4;
  int iVar5;
  byte *pbVar6;
  int iVar7;
  undefined4 uVar8;
  byte bVar9;
  char cVar10;
  char cVar11;
  undefined1 uVar12;
  uint uVar13;
  uint uVar14;
  int iVar15;
  int iVar16;
  undefined8 uVar17;
  int iStack_34;
  char cStack_30;
  char cStack_2f;
  undefined1 uStack_2e;
  undefined1 uStack_2d;
  undefined1 uStack_2c;
  undefined1 uStack_2b;
  undefined1 uStack_2a;
  undefined1 uStack_29;
  undefined2 uStack_28;
  undefined2 uStack_26;
  undefined1 uStack_24;
  
  if (param_1 == 0) {
    uVar8 = 0x252;
    uVar14 = _DAT_000649d0;
    goto LAB_0006495a;
  }
  iVar5 = FUN_000409ea();
  pbVar6 = (byte *)FUN_000961ae(*(undefined1 *)(iVar5 + 3));
  if (pbVar6 == (byte *)0x0) {
    uVar8 = 0x25c;
    uVar14 = (*(byte *)(iVar5 + 3) & 0xf) << 0x18;
  }
  else {
    iVar15 = *(int *)(pbVar6 + 0x4b8);
    if (iVar15 == 0) {
      uVar8 = 0x262;
      uVar14 = (*(byte *)(iVar5 + 3) & 0xf) << 0x18;
    }
    else {
      iVar7 = FUN_000581c8(0);
      if (iVar7 != 0) {
        iVar5 = FUN_000409ea(param_1);
        *(undefined1 *)(iVar7 + 0x502) = *(undefined1 *)(iVar5 + 0x147);
        if (*(char *)(iVar5 + 0x1fc) == '\x04') {
          FUN_00042c28(_DAT_000646f4 | (*pbVar6 & 0xf) << 0x18,0x1f9);
          return 0x8b2d;
        }
        FUN_0004bdce(iVar15,4,0);
        uVar14 = _DAT_000646f8;
        if (*(char *)(iVar5 + 0x1fc) == '\b') {
          FUN_00042c28(_DAT_000646f8 | (*pbVar6 & 0xf) << 0x18,0x202);
LAB_000644f8:
          uVar8 = func_0x000955e0(pbVar6,3);
        }
        else {
          if (iVar15 == -0x144c) {
            FUN_00041f90(_DAT_000646f4 | (*pbVar6 & 0xf) << 0x18,0x209,pbVar6[1]);
            return 100;
          }
          if (*(char *)(iVar7 + 0x51c) == '\x01') {
            if (pbVar6 == (byte *)0x0) {
              FUN_00041cde(_DAT_000646f4,0x1ac,0,1,0);
              return 100;
            }
LAB_0006453e:
            FUN_00041cde((*pbVar6 & 0xf) << 0x18 | _DAT_000646f8,0x1b3,
                         *(undefined1 *)(iVar7 + 0x4f3),*(undefined1 *)(iVar7 + 0x4f2),
                         *(undefined1 *)(iVar7 + 0x4f0));
            FUN_00041df4((*pbVar6 & 0xf) << 0x18 | uVar14,0x1b6,*(undefined1 *)(iVar5 + 0x1fc),
                         *(undefined1 *)(iVar15 + 0x144c));
            if (*(byte *)(iVar5 + 0x1fc) < 3) goto LAB_000644f8;
          }
          else {
            if ((*(byte *)(iVar15 + 0x144c) - 1 < 3) && (pbVar6[4] == 1)) goto LAB_0006453e;
            *(undefined1 *)(iVar7 + 0x51c) = 1;
            iVar5 = FUN_000c1e44(iVar7 + 0x300,0x1fc,iVar5 + 0xc);
            if (iVar5 != 0) {
              FUN_00041f90(_DAT_000646fc,0x223,iVar5);
              return 0x8b2d;
            }
            if (pbVar6 == (byte *)0x0) {
              uVar8 = 0x1d4;
              bVar9 = 0;
LAB_000645d2:
              FUN_00041f90(_DAT_000646f4,uVar8,bVar9);
            }
            else {
              iVar5 = *(int *)(pbVar6 + 0x4b8);
              FUN_001031a4(&cStack_30,0);
              if (*(byte *)(iVar7 + 0x4f0) < 3) {
                *(char *)(iVar7 + 0x51d) = *(char *)(iVar7 + 0x51d) + '\x01';
              }
              uVar17 = FUN_00041844();
              uVar8 = FUN_0010338c((int)uVar17,(int)((ulonglong)uVar17 >> 0x20),40000,0);
              *(undefined4 *)(iVar7 + 0x518) = uVar8;
              bVar2 = false;
              bVar1 = false;
              cVar11 = cStack_2f;
              cVar10 = cStack_30;
              for (iVar4 = iVar7; iVar4 != iVar7 + (uint)*(byte *)(iVar7 + 0x4ec) * 4;
                  iVar4 = iVar4 + 4) {
                if (*(char *)(iVar4 + 0x441) == '\0') {
                  bVar1 = true;
                  cVar10 = cVar10 + '\x01';
                }
                else if (*(char *)(iVar4 + 0x441) == '\x01') {
                  cVar11 = cVar11 + '\x01';
                  bVar2 = true;
                }
              }
              if (bVar1) {
                cStack_30 = cVar10;
              }
              if (bVar2) {
                cStack_2f = cVar11;
              }
              piVar3 = (int *)func_0x0009438c(*(undefined1 *)(iVar7 + 1));
              if (piVar3 == (int *)0x0) {
                FUN_00042c28(_DAT_000646f4 | (*(byte *)(iVar7 + 1) & 0xf) << 0x18,0x180);
              }
              else {
                if ((cStack_30 == '\0') || (cStack_2f == '\0')) {
LAB_000646f0:
                  uVar12 = 0;
                }
                else {
                  if (piVar3[2] == 0) {
                    FUN_00041f90(_DAT_00064700,0x3ba,*(undefined1 *)(*piVar3 + 1));
                    goto LAB_000646f0;
                  }
                  iVar4 = func_0x00094418();
                  if ((iVar4 == 0) || (uVar12 = 1, *(char *)((int)piVar3 + 5) != '\x01'))
                  goto LAB_000646f0;
                }
                *(undefined1 *)(piVar3 + 1) = uVar12;
                if ((char)piVar3[1] == '\x01') {
                  iVar16 = *(int *)(pbVar6 + 0x4b0);
                  iStack_34 = 0;
                  iVar4 = func_0x00094418(iVar16);
                  if (iVar4 == 0) {
                    FUN_00041df4((*pbVar6 & 0xf) << 0x18 | _DAT_00064940,0x14c,pbVar6[2],
                                 *(undefined1 *)(iVar16 + 1));
                  }
                  else {
                    FUN_000f4b58(iVar4,*(undefined1 *)(*(int *)(pbVar6 + 0x4ac) + 2),&iStack_34);
                    if (iStack_34 == 0) {
                      FUN_00042c28(_DAT_00064940 | (*pbVar6 & 0xf) << 0x18,0x154);
                    }
                    else {
                      func_0x000bd038(iStack_34,*(undefined4 *)(pbVar6 + 400));
                      func_0x000f593c(iStack_34,pbVar6[4]);
                    }
                  }
                }
                if (((*(char *)(*(int *)(pbVar6 + 0x4b8) + 0x5e) != '\0') && (pbVar6[0x3e9] == 2))
                   && (iVar4 = func_0x00096178(), iVar4 != 0)) {
                  uVar14 = 0;
                  do {
                    uVar13 = uVar14;
                    if ((uint)*(byte *)(iVar7 + 0x4ec) <= (uVar13 & 0xff)) goto LAB_00064770;
                    uVar14 = uVar13 + 1;
                  } while (*(char *)(iVar4 + 0x10) != *(char *)(iVar7 + uVar13 * 4 + 0x440));
                  *(undefined1 *)(iVar7 + 0x4ec) = 1;
                  *(undefined4 *)(iVar7 + 0x440) = *(undefined4 *)(iVar7 + (uVar13 + 0x110) * 4);
                  if (pbVar6[0x11] == 0) {
                    if (cStack_30 != '\0') {
                      cStack_30 = '\x01';
                    }
                  }
                  else if ((pbVar6[0x11] == 1) && (cStack_2f != '\0')) {
                    cStack_2f = '\x01';
                  }
                }
LAB_00064770:
                uStack_2d = (undefined1)piVar3[1];
                uStack_28 = *(undefined2 *)(iVar7 + 0x4ee);
                uStack_2b = *(undefined1 *)(iVar7 + 0x4f0);
                uStack_2c = *(undefined1 *)(iVar7 + 0x43d);
                uStack_2e = *(undefined1 *)(iVar7 + 0x30b);
                uStack_26 = *(undefined2 *)(iVar7 + 0x43e);
                uStack_24 = (undefined1)((*(byte *)(iVar7 + 0x439) & 7) >> 2);
                uStack_29 = *(undefined1 *)(iVar7 + 0x43c);
                iVar4 = FUN_000a4fc8(*(undefined1 *)(*piVar3 + 2),
                                     *(undefined1 *)(*(int *)(pbVar6 + 0x4b8) + 0xd6d));
                if ((iVar4 != 0) && (iVar16 = *(int *)(iVar4 + 0x1a00), iVar16 != 0)) {
                  FUN_00041c70(_DAT_00064944,0x12f,*(undefined1 *)(iVar4 + 0x19b1),
                               *(undefined1 *)(iVar16 + 0xff),cStack_30,cStack_2f);
                  uStack_2a = *(undefined1 *)(iVar4 + 0x19b1);
                  func_0x000b1e60(iVar16,3,0x10,&cStack_30);
                }
              }
              if (((*(char *)(iVar5 + 0x5e) == '\0') || (*(char *)(iVar7 + 0x4ec) != '\x01')) ||
                 (*(char *)(iVar5 + 0xd72) != *(char *)(iVar7 + 0x440))) {
                bVar9 = *(byte *)(iVar7 + 0x4f0);
                if (8 < bVar9) {
                  uVar8 = 0x409;
                  goto LAB_000645d2;
                }
                iVar5 = func_0x0009438c(*(undefined1 *)(iVar7 + 1));
                if (iVar5 == 0) {
                  uVar8 = 0x40f;
LAB_000648b8:
                  uVar14 = _DAT_00064948;
                }
                else {
                  pbVar6 = (byte *)FUN_000961ae(*(undefined1 *)(iVar7 + 0x4f3));
                  if (pbVar6 == (byte *)0x0) {
                    uVar8 = 0x414;
                    goto LAB_000648b8;
                  }
                  if (((*(char *)(iVar7 + 0x43c) != '\0') || (bVar9 != 0)) ||
                     ((*(char *)(*(int *)(pbVar6 + 0x4b8) + 0x5e) == '\0' || (pbVar6[0x3e9] != 2))))
                  {
                    if (*(char *)(*(int *)(pbVar6 + 0x4b0) + 0xfe) != '\0') {
                      iVar5 = func_0x00063cb8(iVar7,*(undefined4 *)(pbVar6 + 0x4b8),pbVar6);
                      if (iVar5 == 0) {
                        func_0x0005e118(iVar7,*(undefined4 *)(pbVar6 + 0x4b0),1);
                        iVar5 = *(int *)(pbVar6 + 0x4b8);
                        goto LAB_000646a6;
                      }
                      FUN_00042c28(_DAT_00064944,0x429);
                      func_0x00061e14(iVar7);
                    }
                    goto LAB_000645d8;
                  }
                  uVar8 = 0x41f;
                  uVar14 = _DAT_00064944 | (*pbVar6 & 0xf) << 0x18;
                }
                FUN_00042c28(uVar14,uVar8);
              }
              else {
                FUN_00041f90(_DAT_000646f8 | (*pbVar6 & 0xf) << 0x18,0x1e2);
LAB_000646a6:
                func_0x0005e438(iVar7,iVar5);
              }
            }
LAB_000645d8:
            func_0x000b7638(iVar15,0);
            FUN_000c1e0c(iVar15 + 0x1688,0x6c,0);
          }
          uVar8 = 0;
        }
        return uVar8;
      }
      uVar8 = 0x269;
      uVar14 = (*(byte *)(iVar5 + 3) & 0xf) << 0x18;
    }
  }
  uVar14 = _DAT_000649d0 | uVar14;
LAB_0006495a:
  FUN_00042c28(uVar14,uVar8);
  return 100;
}



/* ===== FUN_0005de78 @ 0005de78  g0-id0D ===== */

undefined4 FUN_0005de78(void)

{
  return 0;
}



/* ===== FUN_000a4a64 @ 000a4a64  g0-id0E ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

byte FUN_000a4a64(int param_1)

{
  byte bVar1;
  int iVar2;
  int iVar3;
  int iVar4;
  uint uVar5;
  undefined4 uVar6;
  int iVar7;
  
  if (param_1 == 0) {
    uVar6 = 0xac;
    uVar5 = _DAT_000a4b14;
  }
  else {
    iVar2 = FUN_000409ea();
    iVar3 = FUN_000d6a1e(*(undefined2 *)(iVar2 + 0xc));
    if (iVar3 == 0) {
      FUN_00041f90(_DAT_000a4b18 | (*(byte *)(iVar2 + 3) & 0xf) << 0x18,0xb9,
                   *(undefined2 *)(iVar2 + 0xc));
      return 100;
    }
    iVar4 = FUN_000961ae();
    uVar5 = _DAT_000a4b18;
    if (iVar4 == 0) {
      uVar6 = 0xbf;
      bVar1 = *(byte *)(iVar2 + 3);
    }
    else {
      iVar7 = *(int *)(iVar4 + 0x4b8);
      if (iVar7 != 0) {
        if ((*(byte *)(iVar3 + 0x204) & 1) == 0) {
          return *(byte *)(iVar3 + 0x204) & 1;
        }
        FUN_00042c28((*(byte *)(iVar2 + 3) & 0xf) << 0x18 | _DAT_000a4b18,0xd2);
        FUN_000a49d8(iVar7,iVar4,iVar3);
        *(byte *)(iVar3 + 0x234) = *(byte *)(iVar3 + 0x234) & 0xf9;
        FUN_00041f90((*(byte *)(iVar2 + 3) & 0xf) << 0x18 | uVar5,0xdd);
        return 0;
      }
      bVar1 = *(byte *)(iVar2 + 3);
      uVar6 = 0xc6;
    }
    uVar5 = _DAT_000a4b14 | (bVar1 & 0xf) << 0x18;
  }
  FUN_00042c28(uVar5,uVar6);
  return 100;
}



/* ===== FUN_00062ec0 @ 00062ec0  g0-id0F ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00062ec0(int param_1)

{
  byte bVar1;
  ushort uVar2;
  ushort uVar3;
  int iVar4;
  int iVar5;
  uint uVar6;
  byte *pbVar7;
  undefined4 uVar8;
  undefined4 uVar9;
  char *pcVar10;
  undefined4 uVar11;
  byte bVar12;
  char cVar13;
  int iVar14;
  uint uVar15;
  
  if (param_1 == 0) {
    uVar8 = 0xabc;
    uVar6 = DAT_000631c4;
    goto LAB_00062ecc;
  }
  iVar4 = FUN_000409ea();
  iVar5 = FUN_000581c8(0);
  bVar12 = *(byte *)(iVar4 + 3);
  if (iVar5 == 0) {
    uVar8 = 0xac8;
  }
  else {
    pbVar7 = (byte *)FUN_000961ae(bVar12);
    uVar6 = DAT_000631c8;
    if (pbVar7 != (byte *)0x0) {
      pbVar7[0x18d] = pbVar7[0x18d] & 0x7f | 0x40;
      *(undefined4 *)(pbVar7 + 0x10) = *(undefined4 *)(iVar4 + 0x14);
      FUN_00041cde((*(byte *)(iVar4 + 3) & 0xf) << 0x18 | uVar6,0xade,pbVar7[0x11],
                   *(undefined1 *)(*(int *)(pbVar7 + 0x4b0) + 1),
                   *(undefined1 *)(*(int *)(pbVar7 + 0x4ac) + 2));
      FUN_000bd114(pbVar7,iVar4 + 0xc);
      func_0x000bc830(*(undefined4 *)(pbVar7 + 0x4ac),iVar4 + 0xc);
      pbVar7[0x52e] = 1;
      if (pbVar7[0x45e] == 0) {
        FUN_00042c28(uVar6,0xa58);
        goto LAB_00062f76;
      }
      iVar5 = FUN_000c1e44(pbVar7 + 0x460,8,iVar4 + 0x44);
      if (iVar5 == 0) {
        uVar6 = (*(byte *)(iVar4 + 0x4a) & 3) >> 1;
        pbVar7[0x45e] = (byte)uVar6;
        if ((uVar6 == 0) || ((pbVar7[0x466] & 3) != 3)) goto LAB_00062f76;
        pcVar10 = *(char **)(pbVar7 + 0x4ac);
        if (pcVar10 == (char *)0x0) {
          FUN_00041f90(DAT_000631d0,0x868,0);
        }
        else {
          uVar6 = (uint)(byte)pcVar10[2];
          cVar13 = pcVar10[3];
          if ((uVar6 < 0x10) && (cVar13 == '\x01')) {
            cVar13 = *pcVar10;
            uVar2 = *(ushort *)(pbVar7 + 0x460);
            uVar15 = (uint)(byte)pcVar10[1];
            iVar5 = FUN_000f4f48(cVar13,uVar15);
            if ((iVar5 != 0) && (*(int *)(iVar5 + 0x2a0) != 0)) {
              uVar3 = *(ushort *)(pbVar7 + 0x462);
              bVar12 = pbVar7[0x464];
              bVar1 = pbVar7[0x465];
              iVar5 = *(int *)(iVar5 + 0x2a0) + uVar6 * 0x80;
              *(uint *)(iVar5 + 0x104) = (uVar2 & 0xff) << 8 | (uint)(uVar2 >> 8);
              *(uint *)(iVar5 + 0x108) =
                   (uint)bVar1 |
                   ((uint)bVar12 | ((uVar3 & 0xff) << 8 | (uint)(uVar3 >> 8)) << 8) << 8;
              goto LAB_000630a0;
            }
            uVar9 = 0x884;
            uVar8 = DAT_000631d8;
          }
          else {
            uVar9 = 0x871;
            iVar5 = 0x10;
            uVar8 = DAT_000631d4;
            uVar15 = uVar6;
          }
          FUN_00041cde(uVar8,uVar9,cVar13,uVar15,iVar5);
        }
LAB_000630a0:
        pcVar10 = *(char **)(pbVar7 + 0x4ac);
        if (pcVar10 == (char *)0x0) {
          FUN_00041f90(DAT_000631d0,0x8e4,0);
        }
        else {
          bVar12 = pcVar10[2];
          cVar13 = pcVar10[3];
          if ((bVar12 < 0x10) && (cVar13 == '\x01')) {
            cVar13 = *pcVar10;
            bVar12 = pcVar10[1];
            iVar5 = FUN_000f4f48(cVar13,bVar12);
            if (iVar5 != 0) {
              *(uint *)(*(int *)(iVar5 + 0x2a0) + 0x50) =
                   *(uint *)(*(int *)(iVar5 + 0x2a0) + 0x50) | 0x80000000;
              goto LAB_000630b4;
            }
            uVar11 = 0x8f7;
            uVar8 = 0;
            uVar9 = DAT_000631d8;
          }
          else {
            uVar8 = 0x10;
            uVar11 = 0x8ed;
            uVar9 = DAT_000631d4;
          }
          FUN_00041cde(uVar9,uVar11,cVar13,bVar12,uVar8);
        }
LAB_000630b4:
        pcVar10 = *(char **)(pbVar7 + 0x4ac);
        if (pcVar10 == (char *)0x0) {
          FUN_00041f90(DAT_000631d0,0x90a,0);
        }
        else {
          bVar12 = pcVar10[2];
          cVar13 = pcVar10[3];
          if ((bVar12 < 0x10) && (cVar13 == '\x01')) {
            cVar13 = *pcVar10;
            bVar12 = pcVar10[1];
            iVar5 = FUN_000f4f48(cVar13,bVar12);
            if (iVar5 != 0) {
              *(uint *)(*(int *)(iVar5 + 0x2a0) + 0x50) =
                   *(uint *)(*(int *)(iVar5 + 0x2a0) + 0x50) | 0x40000000;
              goto LAB_000630c8;
            }
            uVar11 = 0x91d;
            uVar8 = 0;
            uVar9 = DAT_0006325c;
          }
          else {
            uVar8 = 0x10;
            uVar11 = 0x913;
            uVar9 = DAT_000631d4;
          }
          FUN_00041cde(uVar9,uVar11,cVar13,bVar12,uVar8);
        }
LAB_000630c8:
        FUN_000f586c(*(undefined4 *)(pbVar7 + 0x4ac),1);
        pcVar10 = *(char **)(pbVar7 + 0x4ac);
        if (pcVar10 != (char *)0x0) {
          bVar12 = pcVar10[2];
          cVar13 = pcVar10[3];
          if ((bVar12 < 0x10) && (cVar13 == '\x01')) {
            cVar13 = *pcVar10;
            bVar12 = pcVar10[1];
            iVar5 = FUN_000f4f48(cVar13,bVar12);
            if (iVar5 != 0) {
              *(uint *)(*(int *)(iVar5 + 0x2a0) + 8) =
                   *(uint *)(*(int *)(iVar5 + 0x2a0) + 8) | 0x1000;
              goto LAB_00062f76;
            }
            uVar11 = 0x8d2;
            uVar8 = 0;
            uVar9 = DAT_0006325c;
          }
          else {
            uVar8 = 0x10;
            uVar11 = 0x8c8;
            uVar9 = DAT_00063260;
          }
          FUN_00041cde(uVar9,uVar11,cVar13,bVar12,uVar8);
          goto LAB_00062f76;
        }
        uVar9 = 0x8bf;
        iVar5 = 0;
        uVar8 = DAT_000631d0;
      }
      else {
        uVar9 = 0xa5f;
        uVar8 = _DAT_000631cc;
      }
      FUN_00041f90(uVar8,uVar9,iVar5);
LAB_00062f76:
      if (*(ushort *)(iVar4 + 0x12) != 0) {
        *(uint *)(*(int *)(pbVar7 + 400) + 0x10) = (uint)*(ushort *)(iVar4 + 0x12);
      }
      if (*(int *)(*(int *)(pbVar7 + 400) + 0x10) != 0) {
        FUN_00041f90(DAT_000631c8 | (*pbVar7 & 0xf) << 0x18,0xa85,*(undefined2 *)(iVar4 + 0x12));
        FUN_000f4f64(*(undefined4 *)(pbVar7 + 0x4ac),*(undefined2 *)(iVar4 + 0x12));
      }
      FUN_000f50b4(*(undefined4 *)(pbVar7 + 0x4ac));
      FUN_000c1e44(pbVar7 + 0x10,4,iVar4 + 0x14);
      if (*(int *)(iVar4 + 0x1c) == 1) {
        iVar14 = *(int *)(pbVar7 + 0x4b0);
        iVar5 = *(int *)(iVar14 + 0x2a0);
        *(uint *)(iVar5 + 0x50) = *(uint *)(iVar5 + 0x50) | 0x20000;
        iVar5 = *(int *)(iVar14 + 0x2a0);
        *(uint *)(iVar5 + 0x50) = *(uint *)(iVar5 + 0x50) | 0x10000;
      }
      *(byte *)(*(int *)(pbVar7 + 400) + 0x58) =
           *(byte *)(*(int *)(pbVar7 + 400) + 0x58) & 0xfb | (pbVar7[0x11] != 0) << 2;
      iVar5 = *(int *)(pbVar7 + 400);
      if (pbVar7[0x11] == 0) {
        bVar12 = *(byte *)(iVar5 + 0x34c) & 0xfe | *(byte *)(iVar4 + 0x42) & 1;
      }
      else {
        bVar12 = *(byte *)(iVar5 + 0x34c) & 0xfd | (*(byte *)(iVar4 + 0x42) & 1) << 1;
      }
      *(byte *)(iVar5 + 0x34c) = bVar12;
      iVar14 = *(int *)(pbVar7 + 400);
      iVar5 = FUN_000c1e44(iVar14 + 0x24,0x21,iVar4 + 0x20);
      if (iVar5 == 0) {
        *(undefined1 *)(iVar14 + 0x44) = 0;
        return 0;
      }
      FUN_00041f90(DAT_000631c4 | (*(byte *)(iVar4 + 3) & 0xf) << 0x18,0xaa5,iVar5);
      return 0x8b2d;
    }
    bVar12 = *(byte *)(iVar4 + 3);
    uVar8 = 0xacf;
  }
  uVar6 = DAT_000631c4 | (uint)(bVar12 & 0xf) << 0x18;
LAB_00062ecc:
  FUN_00042c28(uVar6,uVar8);
  return 100;
}



/* ===== FUN_0005e28c @ 0005e28c  g0-id10 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0005e28c(int param_1)

{
  int iVar1;
  int iVar2;
  uint uVar3;
  undefined4 uVar4;
  
  if (param_1 == 0) {
    uVar4 = 0xbab;
    uVar3 = _DAT_0005e2f0;
  }
  else {
    iVar1 = FUN_000409ea();
    iVar2 = FUN_000961ae(*(undefined1 *)(iVar1 + 3));
    if (iVar2 != 0) {
      func_0x000bc830(*(undefined4 *)(iVar2 + 0x4ac),iVar1 + 0x14);
      *(undefined1 *)(iVar2 + 0x52e) = 1;
      FUN_000bd114(iVar2,iVar1 + 0x14);
      if (*(short *)(iVar1 + 0x1a) == 1) {
        FUN_000f50b4(*(undefined4 *)(iVar2 + 0x4ac));
      }
      return 0;
    }
    uVar4 = 2999;
    uVar3 = _DAT_0005e2f0 | (*(byte *)(iVar1 + 3) & 0xf) << 0x18;
  }
  FUN_00042c28(uVar3,uVar4);
  return 100;
}



/* ===== FUN_00062e1c @ 00062e1c  g0-id11 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00062e1c(int param_1)

{
  byte bVar1;
  int iVar2;
  uint uVar3;
  int iVar4;
  undefined1 *puVar5;
  undefined4 uVar6;
  
  if (param_1 == 0) {
    FUN_00042c28(_DAT_00062eb4,0xb1a);
    return 100;
  }
  iVar2 = FUN_000409ea();
  if (*(int *)(iVar2 + 0xc) == 0) {
    return 0;
  }
  bVar1 = *(byte *)(iVar2 + 3);
  iVar2 = FUN_000bcdc4(bVar1);
  if ((iVar2 == 0) || (*(int *)(iVar2 + 0x1a00) == 0)) {
    uVar6 = 0xaf2;
  }
  else {
    iVar4 = FUN_000581c8(0);
    if (iVar4 != 0) {
      puVar5 = (undefined1 *)func_0x000a4ca4(iVar2,bVar1);
      if (puVar5 != (undefined1 *)0x0) {
        if (puVar5[0xe] == '\x02') {
          *(undefined4 *)(*(int *)(iVar2 + 0x1a00) + 0xf0) = *(undefined4 *)(puVar5 + 0x10);
          FUN_00041df4(_DAT_00062ebc | (uint)(bVar1 & 0xf) << 0x18,0xb07,*puVar5,puVar5[0x10]);
          func_0x0005fbc0(iVar4,iVar2);
          return 0;
        }
        return 0;
      }
      uVar6 = 0xafe;
      uVar3 = _DAT_00062ebc;
      goto LAB_00062e5a;
    }
    uVar6 = 0xaf8;
  }
  uVar3 = _DAT_00062eb8;
LAB_00062e5a:
  FUN_00042c28(uVar3,uVar6);
  return 0;
}



/* ===== FUN_0005de7c @ 0005de7c  g0-id12 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined1 FUN_0005de7c(int param_1)

{
  int iVar1;
  byte *pbVar2;
  uint uVar3;
  undefined4 uVar4;
  int iVar5;
  int iVar6;
  uint uVar7;
  int iVar8;
  
  if (param_1 == 0) {
    uVar4 = 0x175;
    uVar3 = _DAT_0005df98;
  }
  else {
    iVar1 = FUN_000409ea();
    pbVar2 = (byte *)FUN_000961ae(*(undefined1 *)(iVar1 + 0xc));
    if (pbVar2 == (byte *)0x0) {
      FUN_00041f90(_DAT_0005df98 | (*(byte *)(iVar1 + 3) & 0xf) << 0x18,0x182,
                   *(undefined1 *)(iVar1 + 0xc));
      return 100;
    }
    iVar8 = *(int *)(pbVar2 + 400);
    if (*(char *)(iVar1 + 0xd) == '\0') {
      *(byte *)(iVar8 + 0x58) = *(byte *)(iVar8 + 0x58) & 0xf7;
      return 0;
    }
    FUN_000c1e44(iVar8 + 700,0x70,iVar1 + 0x10);
    iVar1 = *(int *)(pbVar2 + 0x4b0);
    iVar8 = *(int *)(pbVar2 + 0x4b8);
    if ((iVar1 != 0) && (iVar8 != 0)) {
      iVar6 = 0;
      do {
        iVar5 = *(int *)(iVar1 + 0x2a4) + iVar6 * 0x40;
        iVar6 = iVar6 + 1;
        *(uint *)(iVar5 + 0x54) = *(uint *)(iVar5 + 0x54) | 1;
      } while (iVar6 != 0x10);
      if ((*(uint *)(iVar8 + 0x1760) & 0xffff00) == 0) {
        iVar1 = *(int *)(pbVar2 + 400);
        FUN_000f42e4(*(undefined4 *)(pbVar2 + 0x4b0),*(undefined1 *)(iVar1 + 0x2e4),
                     *(undefined1 *)(iVar1 + 0x2c8),*(undefined1 *)(iVar1 + 0x300),
                     *(undefined1 *)(iVar1 + 0x31c));
        uVar3 = 0;
        do {
          uVar7 = uVar3 & 0xff;
          iVar1 = uVar3 * 0x1c + *(int *)(pbVar2 + 400);
          uVar3 = uVar3 + 1;
          FUN_000f4474(*(undefined4 *)(pbVar2 + 0x4b0),*(undefined1 *)(iVar1 + 0x2c4),
                       *(undefined1 *)(iVar1 + 0x2c0),uVar7);
        } while (uVar3 != 4);
        if (*(char *)(iVar8 + 0x1a8f) == '\0') {
          FUN_000f43d4(*(undefined4 *)(pbVar2 + 0x4b0),
                       *(undefined2 *)(*(int *)(pbVar2 + 400) + 0x2cc),
                       *(undefined2 *)(*(int *)(pbVar2 + 400) + 0x2e8));
        }
        FUN_000f436c(*(undefined4 *)(pbVar2 + 0x4b0),*(undefined2 *)(*(int *)(pbVar2 + 400) + 800),
                     *(undefined2 *)(*(int *)(pbVar2 + 400) + 0x304));
      }
      return 0;
    }
    uVar4 = 0x195;
    uVar3 = _DAT_0005df9c | (*pbVar2 & 0xf) << 0x18;
  }
  FUN_00042c28(uVar3,uVar4);
  return 100;
}



/* ===== FUN_000968a4 @ 000968a4  g0-id13 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_000968a4(int param_1)

{
  int iVar1;
  byte *pbVar2;
  uint uVar3;
  undefined4 uVar4;
  int iVar5;
  int iVar6;
  uint uVar7;
  int iVar8;
  uint uVar9;
  undefined1 uStack_24;
  undefined1 uStack_23;
  
  if (param_1 == 0) {
    uVar4 = 0x208;
    uVar3 = _DAT_00096a7c;
  }
  else {
    iVar1 = FUN_000409ea();
    pbVar2 = (byte *)FUN_000961ae(*(undefined1 *)(iVar1 + 0xc));
    if (pbVar2 == (byte *)0x0) {
      FUN_00041f90(_DAT_00096a7c | (*(byte *)(iVar1 + 3) & 0xf) << 0x18,0x214,
                   *(undefined1 *)(iVar1 + 0xc));
      return 100;
    }
    if (*(int *)(pbVar2 + 0x4b0) == 0) {
      FUN_00042c28(_DAT_00096a7c | (*pbVar2 & 0xf) << 0x18,0x1c3);
    }
    else {
      uVar3 = 0;
      uVar4 = 0;
      uVar7 = 0;
      do {
        if (*(int *)(uVar3 * 0x18 + iVar1 + 0x10 + 0xc) == 0) {
          uVar4 = 1;
          uVar7 = uVar7 | 1 << (uVar3 & 0xff) & 0xffffU;
        }
        uVar3 = uVar3 + 1;
      } while (uVar3 != 4);
      func_0x000f5d0c(*(int *)(pbVar2 + 0x4b0),uVar7,uVar4,0);
      FUN_00041df4(_DAT_00096a80 | (*pbVar2 & 0xf) << 0x18,0x1d2,uVar7,uVar4);
    }
    FUN_000c1e44(*(int *)(pbVar2 + 400) + 0x1d0,0x60,iVar1 + 0x10);
    iVar1 = *(int *)(pbVar2 + 0x4b0);
    if (iVar1 != 0) {
      iVar5 = *(int *)(iVar1 + 0x2a4);
      if (iVar5 == 0) {
        FUN_00042c28(_DAT_00096a84,0x80b);
      }
      else {
        iVar6 = *(int *)(pbVar2 + 400);
        uVar9 = *(uint *)(iVar6 + 500);
        uVar3 = *(uint *)(iVar6 + 0x20c);
        uVar7 = *(uint *)(iVar6 + 0x224);
        *(uint *)(iVar5 + 0x5c) =
             *(uint *)(iVar5 + 0x5c) & 0xffff0fff | (*(uint *)(iVar6 + 0x1dc) & 0xf) << 0xc;
        *(uint *)(*(int *)(iVar1 + 0x2a4) + 0x9c) =
             *(uint *)(*(int *)(iVar1 + 0x2a4) + 0x9c) & 0xffff0fff | (uVar9 & 0xf) << 0xc;
        *(uint *)(*(int *)(iVar1 + 0x2a4) + 0xdc) =
             *(uint *)(*(int *)(iVar1 + 0x2a4) + 0xdc) & 0xffff0fff | (uVar3 & 0xf) << 0xc;
        *(uint *)(*(int *)(iVar1 + 0x2a4) + 0x11c) =
             *(uint *)(*(int *)(iVar1 + 0x2a4) + 0x11c) & 0xffff0fff | (uVar7 & 0xf) << 0xc;
      }
      uVar4 = _DAT_00096a84;
      iVar5 = 0;
      uVar3 = 0;
      do {
        if (*(int *)(iVar1 + 0x2a4) == 0) {
          FUN_00041df4(uVar4,0x842,iVar5);
        }
        else {
          iVar8 = *(int *)(iVar1 + 0x2a4) + iVar5 * 0x40;
          iVar6 = iVar5 * 0x18 + *(int *)(pbVar2 + 400);
          *(uint *)(iVar8 + 0x5c) =
               *(uint *)(iVar8 + 0x5c) & 0xfffff087 | (*(uint *)(iVar6 + 0x1d4) & 0xf) << 3 |
               (*(uint *)(iVar6 + 0x1d8) & 0xf) << 8;
        }
        uVar7 = *(uint *)(iVar5 * 0x18 + *(int *)(pbVar2 + 400) + 0x1e0);
        iVar5 = iVar5 + 1;
        if (uVar3 < uVar7) {
          uVar3 = uVar7;
        }
      } while (iVar5 != 4);
      FUN_000c1e0c(&uStack_24,4,0,4);
      uStack_24 = *(undefined1 *)(iVar1 + 1);
      uStack_23 = (undefined1)uVar3;
      iVar5 = FUN_000bfbb8(0xf,&uStack_24,4);
      if (iVar5 == 0) {
        FUN_00041df4(_DAT_00096a8c,0x1d6);
        return 0;
      }
      FUN_00041cde(_DAT_00096a88,0x1d1,iVar5,*(undefined1 *)(iVar1 + 1),uVar3 & 0xff);
      return 0;
    }
    uVar4 = 0x223;
    uVar3 = _DAT_00096a80 | (*pbVar2 & 0xf) << 0x18;
  }
  FUN_00042c28(uVar3,uVar4);
  return 100;
}



/* ===== FUN_00063a2c @ 00063a2c  g0-id15 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

int FUN_00063a2c(int param_1)

{
  undefined1 uVar1;
  byte bVar2;
  byte bVar3;
  byte bVar4;
  byte bVar5;
  undefined1 *puVar6;
  int iVar7;
  byte *pbVar8;
  undefined1 *puVar9;
  uint uVar10;
  undefined2 *puVar11;
  short *psVar12;
  int iVar13;
  undefined4 uVar14;
  int iVar15;
  byte abStack_29 [5];
  
  if (param_1 == 0) {
    uVar14 = 0x43;
    uVar10 = _DAT_00063ca0;
LAB_00063a38:
    FUN_00042c28(uVar10,uVar14);
    return 100;
  }
  iVar7 = FUN_000409ea();
  pbVar8 = (byte *)FUN_000961ae(*(undefined1 *)(iVar7 + 3));
  if (pbVar8 == (byte *)0x0) {
    FUN_00041f90(_DAT_00063ca0,0x50,*(undefined1 *)(iVar7 + 3));
    return 100;
  }
  iVar15 = *(int *)(pbVar8 + 0x4b8);
  if (iVar15 == 0) {
    uVar14 = 0x58;
    uVar10 = _DAT_00063ca4;
    goto LAB_00063a38;
  }
  FUN_00041c70(_DAT_00063ca8 | (*(byte *)(iVar7 + 3) & 0xf) << 0x18,0x5f,
               *(undefined1 *)(iVar7 + 0xd),*(undefined1 *)(iVar7 + 0xf),
               *(undefined1 *)(iVar7 + 0x12),*(undefined1 *)(iVar7 + 0xe));
  pbVar8[0x17] = *(byte *)(iVar7 + 0xc);
  pbVar8[0x14] = *(byte *)(iVar7 + 0xd);
  pbVar8[0x15] = *(byte *)(iVar7 + 0xe);
  pbVar8[0x16] = *(byte *)(iVar7 + 0xf);
  pbVar8[0x19] = *(byte *)(iVar7 + 0x10);
  pbVar8[0x1a] = *(byte *)(iVar7 + 0x12);
  *(undefined1 *)(iVar15 + 0x2a) = *(undefined1 *)(iVar7 + 0x11);
  iVar7 = -((int)((uint)*(byte *)(*(int *)(pbVar8 + 400) + 0x13c) << 0x1b) >> 0x1f);
  if (iVar7 == 0) {
    return 0;
  }
  bVar2 = pbVar8[0x14];
  bVar3 = pbVar8[0x16];
  bVar4 = pbVar8[0x15];
  puVar9 = (undefined1 *)FUN_000bee68(iVar7,600);
  if (puVar9 == (undefined1 *)0x0) {
    uVar14 = 0x2c9;
    uVar10 = _DAT_00063cac | (*pbVar8 & 0xf) << 0x18;
    goto LAB_00063a38;
  }
  *puVar9 = 0;
  puVar9[1] = 0;
  puVar9[2] = 0;
  puVar9[3] = 0;
  abStack_29[0] = 0;
  puVar11 = (undefined2 *)FUN_00040cce();
  *puVar11 = 0xd0;
  *(byte *)(puVar11 + 0xb) = *(byte *)(puVar11 + 0xb) & 0xf0;
  puVar6 = _DAT_00063cb0;
  *(undefined1 *)(puVar11 + 2) = *_DAT_00063cb0;
  *(undefined1 *)((int)puVar11 + 5) = puVar6[1];
  *(undefined1 *)(puVar11 + 3) = puVar6[2];
  *(undefined1 *)((int)puVar11 + 7) = puVar6[3];
  uVar1 = puVar6[5];
  *(undefined1 *)(puVar11 + 4) = puVar6[4];
  *(undefined1 *)((int)puVar11 + 9) = uVar1;
  *(byte *)(puVar11 + 5) = pbVar8[0x494];
  *(byte *)((int)puVar11 + 0xb) = pbVar8[0x495];
  *(byte *)(puVar11 + 6) = pbVar8[0x496];
  *(byte *)((int)puVar11 + 0xd) = pbVar8[0x497];
  *(byte *)(puVar11 + 7) = pbVar8[0x498];
  *(byte *)((int)puVar11 + 0xf) = pbVar8[0x499];
  *(byte *)(puVar11 + 8) = pbVar8[0x494];
  *(byte *)((int)puVar11 + 0x11) = pbVar8[0x495];
  *(byte *)(puVar11 + 9) = pbVar8[0x496];
  *(byte *)((int)puVar11 + 0x13) = pbVar8[0x497];
  *(byte *)(puVar11 + 10) = pbVar8[0x498];
  bVar5 = pbVar8[0x499];
  *(undefined1 *)(puVar11 + 0xc) = 0;
  *(byte *)((int)puVar11 + 0x15) = bVar5;
  *(undefined1 *)((int)puVar11 + 0x19) = 4;
  bVar5 = pbVar8[0x1a];
  *(undefined1 *)(puVar11 + 0xd) = 0x25;
  *(byte *)(puVar11 + 0xe) = bVar5;
  *(byte *)(puVar11 + 0xf) = bVar3;
  abStack_29[0] = 5;
  *(undefined1 *)((int)puVar11 + 0x1b) = 3;
  *(byte *)((int)puVar11 + 0x1d) = bVar2;
  iVar7 = FUN_00101cd0(bVar4,(int)puVar11 + 0x1f,abStack_29);
  if (iVar7 == 0) {
    iVar7 = (int)puVar11 + 0x1f + (uint)abStack_29[0];
    if (*(char *)(*(int *)(pbVar8 + 400) + 0x196) == '\x01') {
      if (2 < bVar4) {
        iVar13 = FUN_00101be0(bVar2,bVar4,iVar7,abStack_29);
        if (iVar13 != 0) {
          bVar2 = *pbVar8;
          uVar14 = 0x407;
          goto LAB_00063baa;
        }
        iVar7 = iVar7 + (uint)abStack_29[0];
      }
      uVar10 = (iVar7 - (int)(puVar11 + 0xc)) + 0x18U & 0xffff;
      FUN_00041f90(_DAT_00063cb4 | (*pbVar8 & 0xf) << 0x18,0x414,uVar10);
    }
    else {
      uVar10 = (iVar7 - (int)(puVar11 + 0xc)) + 0x18U & 0xffff;
    }
    if (uVar10 != 0) {
      psVar12 = (short *)FUN_00040cba(puVar9);
      FUN_000c1e0c(psVar12,0x21,0);
      *(undefined1 *)(psVar12 + 1) = 0x18;
      *psVar12 = (short)uVar10 + -0x18;
      *(undefined2 *)((int)psVar12 + 9) = *(undefined2 *)(pbVar8 + 0xacc);
      *(byte *)((int)psVar12 + 7) = *(byte *)((int)psVar12 + 7) & 0xf | 0x50;
      *(byte *)(psVar12 + 9) = *(byte *)(psVar12 + 9) & 0xf9 | 2;
      iVar7 = FUN_000bfe54(iVar15,pbVar8,puVar9);
      if (iVar7 == 0) {
        return 0;
      }
      thunk_FUN_000beff8(puVar9);
      FUN_00042c28(_DAT_00063cac | (*pbVar8 & 0xf) << 0x18,0x2ed);
      return iVar7;
    }
  }
  else {
    uVar14 = 0x3fa;
    bVar2 = *pbVar8;
LAB_00063baa:
    FUN_00042c28(_DAT_00063cac | (bVar2 & 0xf) << 0x18,uVar14);
  }
  thunk_FUN_000beff8(puVar9);
  FUN_00042c28(_DAT_00063cac | (*pbVar8 & 0xf) << 0x18,0x2d7);
  return 0x8b2d;
}



/* ===== FUN_00062d88 @ 00062d88  g0-id16 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00062d88(int param_1)

{
  undefined1 uVar1;
  int iVar2;
  int iVar3;
  undefined4 uVar4;
  int iVar5;
  
  if (param_1 == 0) {
    uVar4 = 0x127;
  }
  else {
    iVar2 = FUN_000409ea();
    iVar3 = FUN_000fe578(0,*(undefined1 *)(iVar2 + 3));
    if (iVar3 == 0) {
      FUN_00041f90(_DAT_00062e18,0x133,*(undefined1 *)(iVar2 + 3));
      return 100;
    }
    iVar5 = *(int *)(iVar3 + 0x4b8);
    if (iVar5 != 0) {
      uVar1 = *(undefined1 *)(iVar3 + 0x22);
      FUN_000c1e44(iVar3 + 0x10,4,iVar2 + 0xc);
      FUN_000c1e44(iVar3 + 0x14,0x20,iVar2 + 0x10);
      *(undefined1 *)(iVar3 + 0x22) = uVar1;
      *(byte *)(*(int *)(iVar3 + 400) + 0x234) =
           *(byte *)(*(int *)(iVar3 + 400) + 0x234) & 0xdf | (*(byte *)(iVar2 + 0x32) & 1) << 5;
      if (*(char *)(iVar2 + 0x30) == '\x01') {
        FUN_000616ec(iVar5,iVar3,*(undefined1 *)(iVar2 + 0xc),*(undefined1 *)(iVar2 + 0xe));
      }
      return 0;
    }
    uVar4 = 0x139;
  }
  FUN_00042c28(_DAT_00062e18,uVar4);
  return 100;
}



/* ===== FUN_0005f950 @ 0005f950  g0-id17 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0005f950(int param_1)

{
  int iVar1;
  undefined4 uVar2;
  
  if (param_1 == 0) {
    uVar2 = 0x37e;
  }
  else {
    iVar1 = FUN_000409ea();
    iVar1 = FUN_000fe578(0,*(undefined1 *)(iVar1 + 3));
    if (iVar1 != 0) {
      func_0x0005f8fc();
      return 0;
    }
    uVar2 = 0x388;
  }
  FUN_00042c28(_DAT_0005f980,uVar2);
  return 100;
}



/* ===== FUN_0005f8bc @ 0005f8bc  g0-id18 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0005f8bc(int param_1)

{
  int iVar1;
  int iVar2;
  uint uVar3;
  undefined4 uVar4;
  
  if (param_1 == 0) {
    uVar4 = 0x39a;
    uVar3 = _DAT_0005f8f8;
  }
  else {
    iVar1 = FUN_000409ea();
    iVar2 = FUN_000fe578(0,*(undefined1 *)(iVar1 + 3));
    if (iVar2 != 0) {
      func_0x0005f868();
      return 0;
    }
    uVar4 = 0x3a6;
    uVar3 = _DAT_0005f8f8 | (*(byte *)(iVar1 + 3) & 0xf) << 0x18;
  }
  FUN_00042c28(uVar3,uVar4);
  return 100;
}



/* ===== FUN_00061648 @ 00061648  g0-id19 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00061648(int param_1)

{
  int iVar1;
  byte *pbVar2;
  uint uVar3;
  undefined4 uVar4;
  
  if (param_1 == 0) {
    uVar4 = 0x2bf;
    uVar3 = _DAT_000616e4;
  }
  else {
    iVar1 = FUN_000409ea();
    pbVar2 = (byte *)FUN_000961ae(*(undefined1 *)(iVar1 + 3));
    if (pbVar2 != (byte *)0x0) {
      uVar4 = FUN_000581c8(0);
      if ((pbVar2[0x52f] & 0xf) != 1) {
        FUN_000f49c8(*(undefined4 *)(pbVar2 + 0x4ac));
      }
      FUN_000f4b0c(*(undefined4 *)(pbVar2 + 0x4b0));
      uVar3 = _DAT_000616e8;
      pbVar2[0xe] = 1;
      FUN_00041df4(uVar3 | (*pbVar2 & 0xf) << 0x18,0x2ad,pbVar2[4],pbVar2[0x10]);
      func_0x00096e44(uVar4,*(undefined4 *)(pbVar2 + 0x4b8),pbVar2 + 0x10);
      FUN_000b819c(*(undefined4 *)(pbVar2 + 0x4b0),pbVar2[4]);
      FUN_000b81dc(*(undefined4 *)(pbVar2 + 0x4b8),pbVar2 + 0x10);
      return 0;
    }
    uVar4 = 0x2ca;
    uVar3 = _DAT_000616e4 | (*(byte *)(iVar1 + 3) & 0xf) << 0x18;
  }
  FUN_00042c28(uVar3,uVar4);
  return 100;
}



/* ===== FUN_0005dfa0 @ 0005dfa0  g0-id1C-BA-notify ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0005dfa0(void)

{
  byte bVar1;
  byte bVar2;
  byte bVar3;
  int iVar4;
  byte *pbVar5;
  int iVar6;
  undefined4 uVar7;
  
  iVar4 = FUN_000409ea();
  bVar1 = *(byte *)(iVar4 + 1);
  bVar2 = *(byte *)(iVar4 + 2);
  bVar3 = *(byte *)(iVar4 + 3);
  iVar4 = FUN_00102822(0xcc,6);
  if (iVar4 == 0) {
    FUN_00042c28(_DAT_0005e020,0x323);
    uVar7 = 0x67;
  }
  else {
    pbVar5 = (byte *)FUN_000409ea();
    *pbVar5 = *pbVar5 & 0xf0 | 2;
    pbVar5[6] = 0xb;
    pbVar5[7] = 0;
    pbVar5[1] = pbVar5[1] & 0xf | bVar1 & 0xf0;
    pbVar5[2] = bVar2;
    pbVar5[3] = bVar3;
    pbVar5[8] = 0;
    pbVar5[0xd0] = 1;
    iVar6 = FUN_00102760(iVar4);
    uVar7 = 0;
    if (iVar6 != 0) {
      thunk_FUN_000beff8(iVar4);
      FUN_00041f90(_DAT_0005e024,0x339,iVar6);
      uVar7 = 0;
    }
  }
  return uVar7;
}



/* ===== FUN_000b568c @ 000b568c  g0-id1D ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

int FUN_000b568c(int param_1)

{
  byte bVar1;
  int iVar2;
  undefined4 uVar3;
  undefined1 auStack_4c [64];
  
  FUN_001031a4(auStack_4c,0,0x3c);
  if (param_1 == 0) {
    uVar3 = 0xead;
  }
  else {
    iVar2 = FUN_000409ea(param_1);
    if (iVar2 != 0) {
      bVar1 = *(byte *)(iVar2 + 3);
      iVar2 = FUN_000c1e44(auStack_4c,0x3c,iVar2 + 0xc);
      if (iVar2 != 0) {
        FUN_00041f90(_DAT_000b5718 | (uint)(bVar1 & 0xf) << 0x18,0xebe);
        return 0x8b2d;
      }
      if (*(code **)(_DAT_000b571c + 0x378) == (code *)0x0) {
        return 0;
      }
      iVar2 = (**(code **)(_DAT_000b571c + 0x378))(bVar1,auStack_4c,0);
      if (iVar2 == 0) {
        return 0;
      }
      FUN_00041f90(_DAT_000b5720 | (uint)(bVar1 & 0xf) << 0x18,0xec9,iVar2);
      return iVar2;
    }
    uVar3 = 0xeb4;
  }
  FUN_00042c28(_DAT_000b5718,uVar3);
  return 100;
}



/* ===== FUN_00087800 @ 00087800  g0-id1E ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00087800(int param_1)

{
  int iVar1;
  int iVar2;
  uint uVar3;
  undefined4 uVar4;
  
  if (param_1 == 0) {
    uVar4 = 0x20c;
    uVar3 = _DAT_00087858;
  }
  else {
    iVar1 = FUN_000409ea();
    uVar4 = *(undefined4 *)(iVar1 + 0xc);
    iVar2 = FUN_000961ae(*(undefined1 *)(iVar1 + 3));
    if (iVar2 == 0) {
      FUN_00041f90(_DAT_00087858,0x218,*(undefined1 *)(iVar1 + 3));
      return 100;
    }
    if (*(int *)(iVar2 + 0x4b0) != 0) {
      FUN_000409ea(uVar4);
      thunk_FUN_000beff8(uVar4);
      return 0;
    }
    uVar4 = 0x21e;
    uVar3 = _DAT_00087858 | (*(byte *)(iVar1 + 3) & 0xf) << 0x18;
  }
  FUN_00042c28(uVar3,uVar4);
  return 100;
}



/* ===== FUN_00085630 @ 00085630  g0-id20 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

int FUN_00085630(int param_1)

{
  byte *pbVar1;
  uint uVar2;
  int iVar3;
  byte *pbVar4;
  undefined4 uVar5;
  uint uVar6;
  ushort uVar7;
  uint uVar8;
  int iStack_280;
  byte bStack_27c;
  char cStack_27b;
  undefined1 auStack_278 [6];
  undefined1 auStack_272 [602];
  
  if (param_1 == 0) {
    FUN_00042c28(_DAT_0008585c,0x1c9);
  }
  else {
    iVar3 = FUN_000409ea();
    pbVar4 = (byte *)FUN_000fe578(0,*(undefined1 *)(iVar3 + 3));
    if (pbVar4 != (byte *)0x0) {
      uVar7 = *(short *)(iVar3 + 4) - 0xc;
      if ((uVar7 < 0x269) && (*(uint *)(iVar3 + 0xc) < 0x261)) {
        FUN_000c1e0c(&iStack_280,0x268,0);
        iVar3 = FUN_000c1e44(&iStack_280,0x268,iVar3 + 0xc,uVar7);
        uVar2 = _DAT_00085860;
        if (iVar3 == 0) {
          FUN_00041df4((*pbVar4 & 0xf) << 0x18 | _DAT_00085860,0x1eb,bStack_27c,iStack_280);
          FUN_00041f90((*pbVar4 & 0xf) << 0x18 | uVar2,0x1f0,cStack_27b);
          iVar3 = iStack_280;
          uVar6 = (uint)bStack_27c;
          if (cStack_27b == '\0') {
            iVar3 = FUN_000fdb72(pbVar4,&iStack_280);
            if (iVar3 != 0) {
LAB_000857d2:
              FUN_00041cde((*pbVar4 & 0xf) << 0x18 | uVar2,0x1fb,iVar3,bStack_27c,iStack_280);
              return iVar3;
            }
          }
          else if ((uVar6 == 0xc) || (uVar6 - 0x11 < 2)) {
            if (iStack_280 == 8) {
              if (*(int *)(pbVar4 + uVar6 * 0x14 + 0x24c) != 0) {
                FUN_000bf24c(0xd6b,0x112);
              }
              pbVar1 = pbVar4 + (uint)bStack_27c * 0x14 + 0x24c;
              pbVar1[0] = 0;
              pbVar1[1] = 0;
              pbVar1[2] = 0;
              pbVar1[3] = 0;
              pbVar1 = pbVar4 + (uint)bStack_27c * 0x14 + 0x250;
              pbVar1[0] = 0;
              pbVar1[1] = 0;
              pbVar1[2] = 0;
              pbVar1[3] = 0;
              pbVar1 = pbVar4 + (uint)bStack_27c * 0x14 + 0x254;
              pbVar1[0] = 0;
              pbVar1[1] = 0;
              pbVar1[2] = 0;
              pbVar1[3] = 0;
              FUN_000c1e0c(pbVar4 + (uint)bStack_27c * 0x14 + 600,6);
              return 0;
            }
            uVar8 = iStack_280 - 6;
            if ((*(uint *)(pbVar4 + uVar6 * 0x14 + 0x254) < uVar8) &&
               (*(int *)(pbVar4 + uVar6 * 0x14 + 0x24c) != 0)) {
              FUN_000bf24c(0xd6b,0x11e);
              pbVar1 = pbVar4 + (uint)bStack_27c * 0x14 + 0x24c;
              pbVar1[0] = 0;
              pbVar1[1] = 0;
              pbVar1[2] = 0;
              pbVar1[3] = 0;
            }
            if (*(int *)(pbVar4 + (uint)bStack_27c * 0x14 + 0x24c) == 0) {
              iVar3 = FUN_000bf128(0xd6b,0x125,0,iVar3 - 6U & 0xffff);
              if (iVar3 == 0) {
                FUN_00041f90(_DAT_00085864,0x128);
                iVar3 = 0x67;
                goto LAB_000857d2;
              }
              *(int *)(pbVar4 + (uint)bStack_27c * 0x14 + 0x24c) = iVar3;
              *(uint *)(pbVar4 + (uint)bStack_27c * 0x14 + 0x254) = uVar8;
            }
            iVar3 = FUN_000c1e44(*(undefined4 *)(pbVar4 + (uint)bStack_27c * 0x14 + 0x24c),
                                 *(undefined4 *)(pbVar4 + (uint)bStack_27c * 0x14 + 0x254),
                                 auStack_272,uVar8);
            if (iVar3 == 0) {
              iVar3 = FUN_000c1e44(pbVar4 + (uint)bStack_27c * 0x14 + 600,6,auStack_278);
              if (iVar3 == 0) {
                *(uint *)(pbVar4 + (uint)bStack_27c * 0x14 + 0x250) = uVar8;
                return 0;
              }
              uVar5 = 0x13b;
            }
            else {
              uVar5 = 0x134;
            }
            FUN_00041f90(_DAT_00085868,uVar5,iVar3);
            iVar3 = 0x8b2d;
            goto LAB_000857d2;
          }
          return 0;
        }
        FUN_00041f90(_DAT_0008585c | (*pbVar4 & 0xf) << 0x18,0x1e6,iVar3);
      }
      else {
        FUN_00041df4(_DAT_00085860 | (*pbVar4 & 0xf) << 0x18,0x1dc,uVar7);
      }
      return 0x8b2d;
    }
    FUN_00041f90(_DAT_0008585c,0x1d4,*(undefined1 *)(iVar3 + 3));
  }
  return 100;
}



/* ===== FUN_0008f668 @ 0008f668  g0-id22 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0008f668(int param_1)

{
  undefined1 uVar1;
  int iVar2;
  int iVar3;
  int iVar4;
  undefined4 uVar5;
  
  if (param_1 == 0) {
    uVar5 = 0xcd;
  }
  else {
    iVar2 = FUN_000409ea();
    iVar3 = FUN_000409ea(param_1);
    if (1 < *(byte *)(iVar3 + 0xc)) {
      FUN_00041f90(_DAT_0008f710,0xd8);
      return 0x65;
    }
    FUN_0008d19c(*(byte *)(iVar2 + 1) >> 4);
    if ((*_DAT_0008f714 == '\x01') &&
       (iVar4 = FUN_0008dcd0(*(byte *)(iVar2 + 1) >> 4,*(undefined1 *)(iVar3 + 0xc),
                             *(undefined2 *)(iVar3 + 0x10),*(undefined1 *)(iVar3 + 0xf)),
       iVar4 == 100)) {
      FUN_00042c28(_DAT_0008f710,0xe1);
    }
    iVar2 = FUN_000a4fc8(*(byte *)(iVar2 + 1) >> 4,*(undefined1 *)(iVar3 + 0xc));
    if (iVar2 != 0) {
      uVar1 = *(undefined1 *)(iVar2 + 0xdf0);
      if (*(char *)(iVar3 + 0xe) == '\x01') {
        *(undefined1 *)(iVar2 + 0xdf0) = 1;
      }
      iVar4 = FUN_0008f120();
      if (iVar4 != 0) {
        FUN_00041f90(_DAT_0008f710,0xf2,iVar4);
      }
      *(undefined1 *)(iVar2 + 0xdf0) = uVar1;
      iVar2 = _DAT_0008f718 + (uint)*(byte *)(iVar3 + 0xc) * 0x10;
      *(int *)(iVar2 + 4) = *(int *)(iVar2 + 4) + 1;
      *(undefined1 *)(iVar2 + 8) = 1;
      return 0;
    }
    uVar5 = 0xe7;
  }
  FUN_00042c28(_DAT_0008f710,uVar5);
  return 100;
}



/* ===== FUN_0008d4bc @ 0008d4bc  g0-id23 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0008d4bc(int param_1)

{
  int iVar1;
  int iVar2;
  undefined4 uVar3;
  uint uVar4;
  
  if (param_1 == 0) {
    uVar3 = 0x1df;
  }
  else {
    iVar1 = FUN_000409ea();
    iVar2 = FUN_000409ea(param_1);
    FUN_00041cde(_DAT_0008d544,0x1ec,*(undefined1 *)(iVar2 + 0xe),*(undefined1 *)(iVar2 + 0xc),
                 *(undefined1 *)(iVar2 + 0xd));
    iVar1 = FUN_000a4fc8(*(byte *)(iVar1 + 1) >> 4,*(undefined1 *)(iVar2 + 0xe));
    if (iVar1 != 0) {
      *(undefined1 *)(iVar1 + 0xdf0) = *(undefined1 *)(iVar2 + 0xc);
      *(undefined1 *)(iVar1 + 0xdf1) = *(undefined1 *)(iVar2 + 0xd);
      FUN_000a5054();
      uVar4 = (uint)*(byte *)(iVar2 + 0xe);
      if (uVar4 < 2) {
        iVar2 = _DAT_0008d548 + uVar4 * 0x10;
        FUN_00041c70(_DAT_0008d544,0x158,uVar4,*(undefined1 *)(iVar2 + 8),*(undefined1 *)(iVar2 + 9)
                     ,*(undefined4 *)(iVar2 + 0xc));
      }
      FUN_0008d400(iVar1);
      return 0;
    }
    uVar3 = 0x1ef;
  }
  FUN_00042c28(_DAT_0008d540,uVar3);
  return 100;
}



/* ===== FUN_000b55e0 @ 000b55e0  g0-id24 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

int FUN_000b55e0(int param_1,undefined4 param_2,undefined4 param_3,undefined4 param_4)

{
  byte bVar1;
  int iVar2;
  byte *pbVar3;
  undefined4 uVar4;
  undefined4 uVar5;
  int iVar6;
  
  if (param_1 == 0) {
    FUN_00042c28(_DAT_000b5678,0xf00,param_3,param_4,0,param_2);
  }
  else {
    iVar2 = FUN_000409ea();
    pbVar3 = (byte *)FUN_000bc524(*(undefined1 *)(iVar2 + 3));
    if (pbVar3 == (byte *)0x0) {
      uVar5 = 0xf0e;
      bVar1 = *(byte *)(iVar2 + 3);
      uVar4 = _DAT_000b5678;
    }
    else {
      iVar6 = *(int *)(pbVar3 + 0x4b8);
      if (iVar6 != 0) {
        if (*(char *)(_DAT_000b5680 + (uint)*(byte *)(iVar6 + 0xd70)) != '\x01') {
          *(undefined1 *)(_DAT_000b5680 + (uint)*(byte *)(iVar6 + 0xd70)) = 1;
          if (*(code **)(_DAT_000b5684 + 0x3ec) != (code *)0x0) {
            iVar2 = (**(code **)(_DAT_000b5684 + 0x3ec))
                              (pbVar3,iVar6,*(undefined4 *)(iVar2 + 0xc),
                               *(undefined4 *)(iVar2 + 0x10),0,0);
            if (iVar2 == 0) {
              return 0;
            }
            FUN_00041f90(_DAT_000b5688 | (*pbVar3 & 0xf) << 0x18,0xf27,iVar2);
            return iVar2;
          }
        }
        return 0;
      }
      bVar1 = *pbVar3;
      uVar5 = 0xf15;
      uVar4 = _DAT_000b567c;
    }
    FUN_00041f90(uVar4,uVar5,bVar1);
  }
  return 100;
}



/* ===== FUN_00081b18 @ 00081b18  g0-id27 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00081b18(int param_1)

{
  int iVar1;
  int iVar2;
  
  if (param_1 == 0) {
    FUN_00042c28(_DAT_00081b5c,0x292);
  }
  else {
    iVar1 = FUN_000409ea();
    iVar2 = FUN_000b1ee4(*(byte *)(iVar1 + 1) >> 4,*(undefined1 *)(iVar1 + 0xc));
    if (iVar2 != 0) {
      FUN_00041f90(_DAT_00081b64,0x2a2,*(undefined1 *)(iVar1 + 0xd));
      return 0;
    }
    FUN_00041f90(_DAT_00081b60,0x29d,*(undefined1 *)(iVar1 + 0xc));
  }
  return 100;
}



/* ===== FUN_0004bc50 @ 0004bc50  g0-id29 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0004bc50(int param_1)

{
  uint uVar1;
  int iVar2;
  byte *pbVar3;
  undefined4 uVar4;
  int iVar5;
  
  if (param_1 == 0) {
    uVar4 = 100;
  }
  else {
    iVar2 = FUN_000409ea();
    pbVar3 = (byte *)FUN_000961ae(*(undefined1 *)(iVar2 + 3));
    if (pbVar3 == (byte *)0x0) {
      FUN_00041f90(_DAT_0004bcd8,0x5f9,*(undefined1 *)(iVar2 + 3));
    }
    else {
      iVar2 = FUN_000409ea(param_1);
      uVar1 = _DAT_0004bcdc;
      if (*(char *)(iVar2 + 0xd) != '\0') {
        FUN_00041df4(_DAT_0004bcdc,0x601,*(undefined1 *)(iVar2 + 0xc));
        if (*(char *)(iVar2 + 0xc) == '\0') {
          iVar5 = FUN_00094728(0,*(undefined2 *)(iVar2 + 0xe));
          if (iVar5 == 0) {
            FUN_00041f90((*pbVar3 & 0xf) << 0x18 | uVar1,0x568,*(undefined2 *)(iVar2 + 0xe));
          }
          else {
            FUN_0004baf0(pbVar3,iVar5,iVar2 + 0x10,*(undefined1 *)(iVar2 + 0xd));
          }
        }
        return 0;
      }
    }
    uVar4 = 0x8b2d;
  }
  return uVar4;
}



/* ===== FUN_000b5fb2 @ 000b5fb2  g0-id28 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_000b5fb2(void)

{
  int iVar1;
  undefined4 uVar2;
  undefined4 uVar3;
  undefined4 in_r3;
  
  iVar1 = _DAT_000b5fd8;
  uVar2 = FUN_00040eac(_DAT_000b5fd8);
  uVar3 = FUN_00040eac(iVar1 + 0x50);
  FUN_00041df4(_DAT_000b5fdc,0x38d,uVar2,uVar3,in_r3);
  return 0;
}



/* ===== FUN_0004aae4 @ 0004aae4  g0-id2C ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

int FUN_0004aae4(int param_1)

{
  int iVar1;
  int iVar2;
  int iVar3;
  int iVar4;
  undefined4 uVar5;
  undefined4 uVar6;
  uint uStack_198;
  undefined1 auStack_194 [6];
  undefined1 auStack_18e [6];
  byte bStack_188;
  undefined1 uStack_187;
  ushort uStack_186;
  undefined1 uStack_180;
  char cStack_17f;
  undefined1 uStack_17e;
  undefined1 uStack_17c;
  ushort uStack_17b;
  byte bStack_147;
  undefined1 uStack_140;
  byte bStack_13f;
  byte bStack_13e;
  byte bStack_13d;
  byte bStack_13c;
  undefined1 uStack_139;
  undefined1 uStack_138;
  undefined1 uStack_137;
  undefined1 uStack_136;
  undefined1 auStack_123 [6];
  undefined1 uStack_11d;
  undefined1 uStack_11c;
  undefined1 uStack_11a;
  undefined1 uStack_27;
  
  FUN_00042c28(_DAT_0004acb0,0xff);
  if (param_1 == 0) {
    uVar5 = 0x102;
LAB_0004aaf8:
    FUN_00042c28(_DAT_0004acb4,uVar5);
    return 100;
  }
  iVar1 = FUN_000409ea(param_1);
  iVar2 = FUN_000961ae(*(undefined1 *)(iVar1 + 3));
  if (iVar2 == 0) {
    FUN_00041f90(_DAT_0004acb4,0x109,*(undefined1 *)(iVar1 + 3));
  }
  else {
    iVar1 = FUN_000409ea(param_1);
    iVar1 = FUN_000c1e44(&uStack_198,0x1c,iVar1 + 0xc);
    if (iVar1 == 0) {
      iVar1 = func_0x000bd430(iVar2,auStack_194);
      if (iVar1 == 0) {
        uVar5 = 0x118;
        goto LAB_0004aaf8;
      }
      FUN_000c1e0c(&uStack_17c,0x161,0);
      if (cStack_17f == '\x01') {
        uStack_140 = 2;
      }
      else {
        uStack_140 = 1;
      }
      FUN_000c1e0c(&bStack_13f,0x1c,0);
      iVar3 = FUN_000c1e44(&bStack_13f,6,auStack_18e);
      if (iVar3 == 0) {
        uStack_139 = uStack_187;
        bStack_147 = bStack_147 & 0xe1 | 1 | bStack_188 & 2 | (bStack_188 & 1) << 2;
        uStack_137 = 0;
        uStack_17b = uStack_186 / 100;
        uStack_138 = (undefined1)uStack_198;
        uStack_136 = 0xff;
        uStack_17c = 0xff;
        uStack_27 = 0;
        FUN_00041df4(_DAT_0004acb0,0xd2,uStack_198 & 0xff,
                     (uint)bStack_13e * 0x10000 + (uint)bStack_13f * 0x1000000 +
                     (uint)bStack_13d * 0x100 + (uint)bStack_13c);
        if (cStack_17f == '\0') {
LAB_0004ac84:
          iVar1 = FUN_000a61c0(*(undefined4 *)(iVar2 + 0x4b8),iVar2,iVar1,&uStack_17c,_DAT_0004acb8,
                               0);
          if (iVar1 == 0) {
            return 0;
          }
          FUN_00042c28(_DAT_0004acb0,0x129);
          return iVar1;
        }
        FUN_000c1e0c(auStack_123,0x1c,0);
        iVar4 = FUN_000c1e44(auStack_123,6,iVar2 + 0x494);
        if (iVar4 == 0) {
          uStack_11c = *(undefined1 *)(iVar2 + 0x10);
          uStack_11a = 0;
          uStack_11d = uStack_17e;
          *(undefined1 *)(iVar2 + 0xc) = uStack_180;
          FUN_00041cde(_DAT_0004acb0,0xea,uStack_11c,uStack_17e,uStack_180);
          goto LAB_0004ac84;
        }
        uVar5 = 0xde;
      }
      else {
        uVar5 = 0xbc;
      }
      FUN_00041f90(_DAT_0004acb0,uVar5,iVar3);
      uVar6 = 0x121;
      uVar5 = _DAT_0004acb0;
    }
    else {
      uVar6 = 0x110;
      uVar5 = _DAT_0004acb4;
    }
    FUN_00042c28(uVar5,uVar6);
  }
  return 0x8b2d;
}



/* ===== FUN_0004a8e8 @ 0004a8e8  g0-id2D ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0004a8e8(int param_1)

{
  int iVar1;
  int iVar2;
  undefined4 uVar3;
  undefined1 auStack_1c [4];
  undefined1 auStack_18 [4];
  byte bStack_14;
  
  FUN_00042c28(_DAT_0004a9d8,0x192);
  if (param_1 == 0) {
    FUN_00042c28(_DAT_0004a9dc,0x195);
    return 100;
  }
  iVar1 = FUN_000409ea(param_1);
  iVar2 = FUN_000409ea(param_1);
  iVar2 = FUN_000c1e44(auStack_1c,0xc,iVar2 + 0xc);
  if (iVar2 == 0) {
    if (1 < bStack_14) {
      return 0x8b2d;
    }
    iVar2 = FUN_000a4fc8(*(byte *)(iVar1 + 1) >> 4,*(undefined1 *)(iVar1 + 2));
    if (iVar2 == 0) {
      FUN_00041df4(_DAT_0004a9d8,0x1a9,*(byte *)(iVar1 + 1) >> 4,*(undefined1 *)(iVar1 + 2));
      return 0x8b2d;
    }
    if (bStack_14 == 0) {
      iVar1 = FUN_000c1e44(iVar2 + 0xce8,4,auStack_1c);
      if (iVar1 == 0) {
LAB_0004a992:
        if (bStack_14 == 0) {
          FUN_00041c70(_DAT_0004a9d8,0x13f,*(undefined1 *)(iVar2 + 0xce8),
                       *(undefined1 *)(iVar2 + 0xce9),*(undefined1 *)(iVar2 + 0xcea),
                       (*(byte *)(iVar2 + 0xceb) & 0x7f) >> 6);
        }
        else {
          FUN_00041cde(_DAT_0004a9d8,0x145,*(undefined1 *)(iVar2 + 0xcee),
                       *(undefined1 *)(iVar2 + 0xced),*(undefined1 *)(iVar2 + 0xcec));
        }
        return 0;
      }
      uVar3 = 0x1b3;
    }
    else {
      iVar1 = FUN_000c1e44(iVar2 + 0xcec,4,auStack_18);
      if (iVar1 == 0) goto LAB_0004a992;
      uVar3 = 0x1bb;
    }
  }
  else {
    uVar3 = 0x19d;
  }
  FUN_00042c28(_DAT_0004a9dc,uVar3);
  return 0x8b2d;
}



/* ===== FUN_0004a9e0 @ 0004a9e0  g0-id31 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0004a9e0(int param_1)

{
  int iVar1;
  int iVar2;
  undefined4 uVar3;
  uint uVar4;
  bool bVar5;
  undefined1 auStack_30 [6];
  byte bStack_2a;
  byte bStack_29;
  byte bStack_28;
  undefined1 uStack_27;
  undefined1 uStack_26;
  undefined1 auStack_25 [8];
  undefined1 auStack_1d [13];
  
  FUN_00042c28(_DAT_0004aadc,0x151);
  if (param_1 == 0) {
    FUN_00042c28(_DAT_0004aae0,0x154);
    return 100;
  }
  iVar1 = FUN_000409ea(param_1);
  iVar2 = FUN_000961ae(*(undefined1 *)(iVar1 + 3));
  if (iVar2 == 0) {
    FUN_00041f90(_DAT_0004aae0,0x15b,*(undefined1 *)(iVar1 + 3));
  }
  else {
    iVar1 = FUN_000409ea(param_1);
    iVar1 = FUN_000c1e44(auStack_30,0x1d,iVar1 + 0xc);
    if (iVar1 == 0) {
      *(byte *)(iVar2 + 0xd4) = bStack_2a & 0x3f;
      *(byte *)(iVar2 + 0xed) =
           *(byte *)(iVar2 + 0xed) & 2 | bStack_29 & 1 | bStack_29 & 4 | bStack_29 & 8 |
           bStack_29 & 0x10;
      uVar4 = (uint)bStack_29 << 0x1d;
      bVar5 = (int)uVar4 < 0;
      if (bVar5) {
        uVar4 = (uint)bStack_28;
      }
      if (bVar5) {
        *(char *)(iVar2 + 0xd7) = (char)uVar4;
      }
      if ((bStack_29 & 9) != 8) {
        return 0;
      }
      *(undefined1 *)(iVar2 + 0xd9) = uStack_26;
      *(undefined1 *)(iVar2 + 0xd8) = uStack_27;
      iVar1 = FUN_000c1e44(iVar2 + 0xdd,8,auStack_25,8);
      if (iVar1 == 0) {
        iVar1 = FUN_000c1e44(iVar2 + 0xe5,8,auStack_1d,8);
        if (iVar1 == 0) {
          return 0;
        }
        uVar3 = 0x17d;
      }
      else {
        uVar3 = 0x177;
      }
    }
    else {
      uVar3 = 0x164;
    }
    FUN_00042c28(_DAT_0004aae0,uVar3);
  }
  return 0x8b2d;
}



/* ===== FUN_000a1520 @ 000a1520  g0-id2B ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_000a1520(int param_1,undefined4 param_2,undefined4 param_3,undefined4 param_4)

{
  byte bVar1;
  undefined4 uVar2;
  int iVar3;
  int iVar4;
  int iVar5;
  
  if (param_1 == 0) {
    FUN_00042c28(_DAT_000a159c,0x304,param_3,param_4,0,param_2,param_3);
    uVar2 = 0x8b2d;
  }
  else {
    iVar3 = FUN_000409ea();
    iVar4 = FUN_000961ae(*(undefined1 *)(iVar3 + 3));
    bVar1 = *(byte *)(iVar3 + 0xd);
    if ((iVar4 == 0) || (iVar5 = *(int *)(iVar4 + 0x4b8), iVar5 == 0)) {
      FUN_00041cde(_DAT_000a15a0,0x30f,*(undefined1 *)(iVar3 + 3),*(undefined1 *)(iVar3 + 0xc),bVar1
                  );
      uVar2 = 100;
    }
    else {
      if ((bVar1 < 2) || (bVar1 == 10)) {
        if ((int)((uint)*(byte *)(iVar5 + 0x14d0) << 0x1e) < 0) {
          FUN_00041f90(_DAT_000a15a4 | (*(byte *)(iVar5 + 0x14d4) & 0xf) << 0x18,0x556);
        }
        FUN_0004bdce(*(undefined4 *)(iVar4 + 0x4b8),3,0);
      }
      uVar2 = 0;
    }
  }
  return uVar2;
}



/* ===== FUN_0008cfc4 @ 0008cfc4  g0-id2E ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0008cfc4(void)

{
  undefined4 *puVar1;
  
  FUN_00042c28(_DAT_0008cff0,0xa9);
  puVar1 = (undefined4 *)(_DAT_0008cff4 + 0x1a00);
  thunk_FUN_000f5e74(*(undefined4 *)(_DAT_0008cff4 + 0x3568));
  thunk_FUN_000f5e74(*puVar1);
  FUN_00040874(0xb7);
  return 0;
}



/* ===== FUN_000938f6 @ 000938f6  g0-id30 ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_000938f6(int param_1)

{
  int iVar1;
  undefined4 uVar2;
  
  if (param_1 == 0) {
    uVar2 = 100;
  }
  else {
    iVar1 = FUN_000409ea();
    uVar2 = _DAT_00093928;
    *_DAT_00093924 = *(undefined1 *)(iVar1 + 0xc);
    FUN_00041f90(uVar2,0x436);
    FUN_00041f90(_DAT_00093928,0x43d,*(undefined1 *)(iVar1 + 0xd));
    uVar2 = 0;
  }
  return uVar2;
}



/* ===== FUN_00095188 @ 00095188  fw-per-slot-bind-programmer ===== */

undefined4 FUN_00095188(byte *param_1,int param_2,undefined4 param_3,undefined4 param_4)

{
  ushort uVar1;
  int iVar2;
  int iVar3;
  undefined4 uVar4;
  undefined1 uVar5;
  ushort uVar6;
  int iVar7;
  uint uVar8;
  uint uVar9;
  uint uVar10;
  uint uVar11;
  undefined4 uVar12;
  int iVar13;
  uint uVar14;
  uint uVar15;
  uint uVar16;
  undefined4 local_24;
  
  local_24 = param_4;
  if ((param_1 == (byte *)0x0) || (param_2 == 0)) {
    FUN_00041df4(DAT_0009530c,0x1ab,param_1 == (byte *)0x0,param_2 == 0,param_1,param_2,param_3);
    return 100;
  }
  uVar11 = (uint)*(byte *)(param_2 + 1);
  iVar2 = FUN_000d6a1e(*(undefined2 *)(param_2 + 4));
  uVar9 = DAT_00095320;
  if (iVar2 == 0) {
    FUN_00041f90((*param_1 & 0xf) << 0x18 | DAT_00095320,0x1b3,*(undefined2 *)(param_2 + 4));
    return 100;
  }
  iVar13 = uVar11 * 0x20;
  if ((*(char *)(param_2 + 6) == '\0') && (*(char *)(iVar2 + iVar13 + 0xff) != '\x02')) {
    FUN_00042c28((*param_1 & 0xf) << 0x18 | DAT_00095320,0x1bb);
    return 0x8b2d;
  }
  if ((param_1[0x18c] & 0x20) == 0) {
    uVar5 = 2;
  }
  else {
    uVar5 = 1;
  }
  *(undefined1 *)(iVar2 + iVar13 + 0xf1) = uVar5;
  FUN_0005fe40(iVar2,uVar11,1);
  uVar1 = *(ushort *)(param_2 + 2);
  iVar3 = iVar2 + uVar11 * 0x20;
  *(ushort *)(iVar3 + 0x106) = uVar1;
  if ((*(char *)(param_2 + 6) == '\0') && (param_1[4] == 2)) {
    iVar7 = uVar11 * 0x20 + 0xec + iVar2;
    uVar6 = *(ushort *)(iVar7 + 0x10);
    if (uVar1 <= uVar6) {
      uVar6 = uVar1;
    }
    *(ushort *)(iVar7 + 0x10) = uVar6;
  }
  uVar1 = *(ushort *)(iVar3 + 0x106);
  uVar14 = (uint)uVar1;
  uVar8 = (uint)*(ushort *)(iVar2 + 0x18);
  uVar10 = (uint)*(ushort *)(iVar13 + iVar2 + 0xfc);
  uVar15 = uVar10;
  uVar16 = uVar14;
  FUN_00041c70((*param_1 & 0xf) << 0x18 | uVar9,0x1d9,uVar8,uVar11,uVar10,uVar14);
  uVar12 = *(undefined4 *)(param_1 + 0x4b0);
  local_24 = 0;
  if ((uVar8 < 0x80) && (uVar11 < 8)) {
    iVar2 = DAT_00095314 + (uVar8 * 0x28 + uVar11 + 8) * 2;
    if (*(char *)(iVar2 + 5) < '\0') {
      uVar9 = *(ushort *)(iVar2 + 4) & 0xfff;
      iVar2 = FUN_000b286c(uVar12,&local_24);
      if (uVar14 != 0) {
        *(char *)(DAT_0009531c + uVar9 * 0x28) = (char)uVar1 + -1;
      }
      if (uVar10 != 0) {
        iVar13 = uVar9 * 0x28 + DAT_0009531c;
        if ((uint)*(byte *)(iVar13 + 1) < (uVar10 - 1 & 0xff)) {
          *(char *)(iVar13 + 1) = (char)(uVar10 - 1);
        }
      }
      if (iVar2 == 0) {
        FUN_000b285c(uVar12,local_24);
        return 0;
      }
      FUN_00042c28(DAT_00095318,0x468);
      return 0;
    }
    uVar4 = 0x456;
    uVar12 = DAT_00095318;
  }
  else {
    uVar4 = 0x44e;
    uVar12 = DAT_00095310;
  }
  FUN_00041df4(uVar12,uVar4,uVar8,uVar11,uVar15,uVar16,param_3);
  return 0;
}



/* ===== FUN_0005fe40 @ 0005fe40  fw-ba-slot-helper ===== */

void FUN_0005fe40(int param_1,int param_2,int param_3)

{
  int iVar1;
  uint uVar2;
  undefined4 uVar3;
  char cVar4;
  
  if (param_1 == 0) {
    uVar3 = 0xe7;
    uVar2 = DAT_0005feb4;
  }
  else {
    iVar1 = FUN_0009d188(*(undefined1 *)(param_1 + 0x1d));
    if (iVar1 != 0) {
      if ((*(char *)(param_1 + 0x22) == '\x06') || (*(char *)(param_1 + 0x22) == '\b')) {
        uVar2 = *(uint *)(param_1 + 0xe4);
      }
      else {
        uVar2 = (uint)*(ushort *)(param_1 + 0xe0);
      }
      if ((9000 < uVar2) && (8 < *(ushort *)(param_1 + param_2 * 0x20 + 0x106))) {
        cVar4 = *(char *)(iVar1 + 0x1a90);
        if (param_3 == 0) {
          if (cVar4 == '\0') {
            uVar3 = 0x101;
            uVar2 = DAT_0005febc;
            goto LAB_0005fe4e;
          }
          cVar4 = cVar4 + -1;
        }
        else {
          cVar4 = cVar4 + '\x01';
        }
        *(char *)(iVar1 + 0x1a90) = cVar4;
      }
      return;
    }
    uVar3 = 0xef;
    uVar2 = DAT_0005feb8 | (*(byte *)(param_1 + 0x1d) & 0xf) << 0x18;
  }
LAB_0005fe4e:
  FUN_00042c28(uVar2,uVar3);
  return;
}



/* ===== FUN_000d6a1e @ 000d6a1e  fw-object-lookup ===== */

void FUN_000d6a1e(undefined4 param_1)

{
  FUN_00094728(0,param_1);
  return;
}



/* ===== FUN_0005fec0 @ 0005fec0  fw-ba-slot-clear ===== */

void FUN_0005fec0(int param_1,int param_2,uint param_3)

{
  int iVar1;
  
  if (((param_1 == 0) || (param_2 == 0)) || (7 < param_3)) {
    return;
  }
  iVar1 = param_2 + param_3 * 0x20;
  *(undefined1 *)(iVar1 + 0xfe) = 0;
  FUN_0005fe40(param_2,param_3,0);
  *(undefined2 *)(param_2 + (param_3 + 8) * 0x20 + 6) = 0;
  *(undefined1 *)(iVar1 + 0xf1) = 0;
  FUN_000bcd54(param_1,iVar1 + 0xec);
  return;
}



/* ===== FUN_000d5fa6 @ 000d5fa6  alg-key-0x0101-engine ===== */

int FUN_000d5fa6(undefined4 param_1,undefined4 param_2,ushort *param_3,undefined4 param_4,
                undefined4 param_5,undefined4 param_6)

{
  int iVar1;
  int iVar2;
  int iVar3;
  
  iVar3 = 0;
  *(undefined1 *)(param_3 + 2) = 0;
  *(undefined1 *)((int)param_3 + 5) = 0;
  *(undefined1 *)(param_3 + 3) = 0;
  *(undefined1 *)((int)param_3 + 7) = 0;
  FUN_00041c70(DAT_000d6060,0x1a8,*param_3,0xdac,0xdca,param_2,param_3);
  while ((iVar2 = iVar3 * 0xc, *param_3 <= *(ushort *)(iVar2 + DAT_000d6064 + 0x18) ||
         (*(ushort *)(DAT_000d6064 + 0x18 + iVar2 + 2) <= *param_3))) {
    iVar3 = iVar3 + 1;
    if (iVar3 == 0x22) {
      iVar1 = 0;
LAB_000d6008:
      if ((char)param_3[4] == '\x01') {
        *(int *)(param_3 + 2) = iVar1;
        FUN_00085914(param_1,0x101,param_2,param_3,param_5,param_6);
      }
      return iVar1;
    }
  }
  iVar2 = DAT_000d6064 + iVar2;
  if (*(code **)(iVar2 + 0x20) == (code *)0x0) {
    FUN_00041f90(DAT_000d6060 | (*(ushort *)(iVar2 + 0x1c) & 0xff) << 0x10,0x1b2);
    iVar1 = 0;
  }
  else {
    iVar1 = (**(code **)(iVar2 + 0x20))(param_1,param_3);
    if (iVar1 != 0) {
      FUN_00041cde(DAT_000d6060 | (*(ushort *)(iVar2 + 0x1c) & 0xff) << 0x10,0x1b9,iVar3,*param_3,
                   iVar1);
    }
  }
  goto LAB_000d6008;
}



/* ===== FUN_000d5b40 @ 000d5b40  alg-key-0x00FE ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_000d5b40(undefined4 param_1,undefined4 param_2,ushort *param_3)

{
  undefined4 uVar1;
  ushort *puVar2;
  uint uVar3;
  code *pcVar4;
  int iVar5;
  
  uVar3 = (uint)*param_3;
  if (uVar3 != 0) {
    puVar2 = param_3;
    if (uVar3 < 2) {
      iVar5 = 0;
    }
    else {
      if (uVar3 < 0xc9) {
        return 0;
      }
      if (uVar3 < 0xcd) {
        iVar5 = 1;
      }
      else {
        if (3 < uVar3 - 0x12d) {
          return 0;
        }
        iVar5 = 2;
        puVar2 = (ushort *)0xfffffed3;
      }
    }
    pcVar4 = *(code **)(_DAT_000d5b8c + iVar5 * 8 + 4);
    uVar1 = (*pcVar4)(param_1,param_3,puVar2,pcVar4,param_1,param_2,param_3);
    FUN_00041cde(_DAT_000d5b90,0x18c,*param_3,iVar5,uVar1);
  }
  return 0;
}



/* ===== FUN_000d5f80 @ 000d5f80  alg-key-0x0102 ===== */

undefined4
FUN_000d5f80(undefined4 param_1,undefined4 param_2,int param_3,undefined4 param_4,undefined4 param_5
            ,undefined4 param_6)

{
  if (*(char *)(param_3 + 1) == '\x01') {
    *(undefined4 *)(param_3 + 4) = 0;
    FUN_00085914(param_1,0x102,param_2,param_3,param_5,param_6,param_3);
  }
  return 0;
}



/* ===== FUN_00081250 @ 00081250  cfg-key-0x032C-baw-size ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00081250(byte *param_1,undefined4 param_2,byte *param_3)

{
  byte bVar1;
  byte bVar2;
  
  bVar1 = param_3[1];
  bVar2 = param_1[0xda];
  param_1[0xda] = bVar2 & 0xfc | bVar1 & 3;
  param_1[0xda] = bVar2 & 0xf8 | bVar1 & 3 | (*param_3 & 1) << 2;
  FUN_00041df4(_DAT_00081288 | (*param_1 & 0xf) << 0x18,0xd9a,param_3[1],*param_3);
  return 0;
}



/* ===== FUN_00081914 @ 00081914  cfg-key-0x032B ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00081914(byte *param_1,undefined4 param_2,byte *param_3,undefined4 param_4)

{
  undefined4 uVar1;
  uint uVar2;
  
  if (param_3 == (byte *)0x0) {
    uVar2 = (*param_1 & 0xf) << 0x18;
    FUN_00042c28(_DAT_00081948 | uVar2,0x7c5,0,uVar2,param_4);
    uVar1 = 100;
  }
  else {
    uVar1 = 0;
    *(byte *)(*(int *)(param_1 + 400) + 0x19a) =
         *(byte *)(*(int *)(param_1 + 400) + 0x19a) & 0xbf | (*param_3 & 1) << 6;
  }
  return uVar1;
}



/* ===== FUN_0008746c @ 0008746c  cfg-key-0x00D7-send-BAR ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

int FUN_0008746c(byte *param_1,undefined4 param_2,int param_3,undefined4 param_4)

{
  undefined2 uVar1;
  byte bVar2;
  int iVar3;
  byte *pbVar4;
  undefined1 *puVar5;
  undefined2 *puVar6;
  undefined1 *puVar7;
  undefined4 uVar8;
  uint uVar9;
  int iVar10;
  uint uVar11;
  int iVar12;
  
  bVar2 = *(byte *)(param_3 + 6);
  iVar3 = func_0x000bd430(param_1,param_3,param_3,param_4,param_1,param_2,param_3);
  if (iVar3 == 0) {
    uVar8 = 0xb1;
    bVar2 = *param_1;
  }
  else {
    iVar10 = *(int *)(param_1 + 0x4b8);
    if (iVar10 != 0) {
      iVar12 = iVar3 + (uint)bVar2 * 0x20;
      if (*(char *)(iVar12 + 0xff) != '\x02') {
        FUN_00042c28(_DAT_000875c8 | (*param_1 & 0xf) << 0x18,0xbe);
        return 0x8b2d;
      }
      pbVar4 = (byte *)FUN_000961ae(*(undefined1 *)(iVar3 + 0x1d));
      if (pbVar4 == (byte *)0x0) {
        uVar8 = 0x76;
        uVar9 = (*(byte *)(iVar3 + 0x1d) & 0xf) << 0x18;
        uVar11 = _DAT_000875cc;
      }
      else {
        puVar5 = (undefined1 *)FUN_000bee68(1,600);
        if (puVar5 != (undefined1 *)0x0) {
          *puVar5 = 0;
          puVar5[1] = 0;
          puVar5[2] = 0;
          puVar5[3] = 0;
          uVar11 = (uint)*(byte *)(iVar12 + 0xec);
          puVar6 = (undefined2 *)FUN_00040cce();
          *puVar6 = 0x84;
          FUN_000bd0bc(pbVar4,puVar6,iVar3 + 0x12,0);
          *(undefined1 *)(puVar6 + 8) = 4;
          *(char *)((int)puVar6 + 0x11) = (char)(uVar11 << 4);
          puVar7 = (undefined1 *)FUN_00040cba(puVar5);
          FUN_000c1e0c(puVar7,0x21,0);
          uVar1 = *(undefined2 *)(iVar3 + 0x18);
          *puVar7 = 4;
          *(undefined2 *)(puVar7 + 9) = uVar1;
          puVar7[1] = 0;
          puVar7[7] = puVar7[7] & 0xf | 0x50;
          puVar7[2] = 0x10;
          puVar7[7] = *(byte *)(iVar12 + 0xec) & 0xf | 0x50;
          puVar7[0x30] = puVar7[0x30] & 3 | 0x84;
          iVar10 = FUN_000bfe54(iVar10,pbVar4,puVar5);
          if (iVar10 == 0) {
            FUN_0009480c(iVar3 + (uint)bVar2 * 0x20 + 0xec,0);
            return 0;
          }
          FUN_00041f90(_DAT_000875d0 | (*pbVar4 & 0xf) << 0x18,0xa2,iVar10);
          thunk_FUN_000beff8(puVar5);
          return iVar10;
        }
        uVar8 = 0x7e;
        uVar9 = (*pbVar4 & 0xf) << 0x18;
        uVar11 = _DAT_000875d0;
      }
      goto LAB_0008748c;
    }
    bVar2 = *param_1;
    uVar8 = 0xb7;
  }
  uVar9 = (bVar2 & 0xf) << 0x18;
  uVar11 = _DAT_000875c8;
LAB_0008748c:
  FUN_00042c28(uVar11 | uVar9,uVar8);
  return 100;
}



/* ===== FUN_00080e62 @ 00080e62  cfg-key-0x00F1-dump-BA-bitmap ===== */

undefined4 FUN_00080e62(void)

{
  return 0;
}



/* ===== FUN_0008121c @ 0008121c  cfg-key-0x01DB-ampdu-aggr-num ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0008121c(byte *param_1,undefined4 param_2,char *param_3)

{
  undefined2 *puVar1;
  
  puVar1 = _DAT_00081248;
  if (*param_3 == '\0') {
    *_DAT_00081248 = 0;
  }
  else {
    *_DAT_00081248 = *(undefined2 *)(param_3 + 2);
  }
  FUN_00041df4(_DAT_0008124c | (*param_1 & 0xf) << 0x18,0x758,*puVar1);
  return 0;
}



/* ===== FUN_00041e5a @ 00041e5a  cfg-key-0x035D-twt-enable ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00041e5a(byte *param_1,undefined4 param_2,byte *param_3)

{
  param_1[0xda] = param_1[0xda] & 0xbf | (*param_3 & 1) << 6;
  param_1[0xda] = param_1[0xda] & 0x7f | (byte)(((*param_3 & 3) >> 1) << 7);
  FUN_00041df4(_DAT_00041e9c | (*param_1 & 0xf) << 0x18,0x4b6);
  return 0;
}



/* ===== NOFUNC @ 00040d4a  cfg-key-0x0050 ===== */
// function creation failed; first bytes: 
// 00f0d2f8383123ea0003c2f838317047

