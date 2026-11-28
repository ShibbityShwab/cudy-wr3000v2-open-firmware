/* ===== FUN_0006bb9c @ 0006bb9c  cfg401-421-get-current-ration ===== */

undefined4 FUN_0006bb9c(undefined1 *param_1,int param_2)

{
  short sVar1;
  undefined1 uVar2;
  undefined1 uVar3;
  int iVar4;
  uint uVar5;
  short sStack_22;
  undefined4 uStack_20;
  undefined4 uStack_1c;
  
  uStack_20 = 0;
  uStack_1c = 0;
  if (((param_1 != (undefined1 *)0x0) && (param_2 != 0)) &&
     (iVar4 = FUN_000961ae(*param_1), iVar4 != 0)) {
    sStack_22 = 0xfff;
    FUN_001028f4(iVar4,param_2 + 10,6,&sStack_22);
    sVar1 = sStack_22;
    if ((sStack_22 != 0xfff) && (iVar4 = FUN_000e53c4(sStack_22,0,&uStack_20), iVar4 == 0)) {
      uVar2 = FUN_000abb00(uStack_20._1_1_);
      uVar5 = uStack_20 & 0xff;
      *(undefined1 *)(param_2 + 0x15) = uVar2;
      if (uVar5 == 3) {
        uVar2 = 0;
      }
      else if (uVar5 == 4) {
        uVar2 = 1;
      }
      else if (uVar5 == 5) {
        uVar2 = 2;
      }
      else if (uVar5 == 6) {
        uVar2 = 3;
      }
      else {
        uVar2 = 4;
      }
      *(undefined1 *)(param_2 + 0x16) = uVar2;
      *(undefined1 *)(param_2 + 0x17) = (undefined1)uStack_1c;
      *(undefined1 *)(param_2 + 0x18) = uStack_20._3_1_;
      *(undefined1 *)(param_2 + 0x19) = uStack_20._2_1_;
      FUN_000c1e0c(&uStack_20,8,0);
      iVar4 = FUN_0009d4a0(sVar1,0,&uStack_20);
      if (iVar4 != 0) {
        *(undefined1 *)(param_2 + 0x1a) = 0x2d;
        *(undefined1 *)(param_2 + 0x1c) = 0;
        *(undefined1 *)(param_2 + 0x1b) = 0x8b;
        *(undefined1 *)(param_2 + 0x1d) = 0;
        return 0;
      }
      uVar2 = 0;
      *(undefined1 *)(param_2 + 0x1a) = 0;
      *(undefined1 *)(param_2 + 0x1b) = 0;
      *(undefined1 *)(param_2 + 0x1c) = 0;
      *(undefined1 *)(param_2 + 0x1d) = 0;
      uVar3 = FUN_000abb00(uStack_20._1_1_);
      uVar5 = uStack_20 & 0xff;
      *(undefined1 *)(param_2 + 0x10) = uVar3;
      if (uVar5 != 3) {
        if (uVar5 == 4) {
          uVar2 = 1;
        }
        else if (uVar5 == 5) {
          uVar2 = 2;
        }
        else if (uVar5 == 6) {
          uVar2 = 3;
        }
        else {
          uVar2 = 4;
        }
      }
      *(undefined1 *)(param_2 + 0x11) = uVar2;
      *(undefined1 *)(param_2 + 0x12) = (undefined1)uStack_1c;
      *(undefined1 *)(param_2 + 0x13) = uStack_20._3_1_;
      *(undefined1 *)(param_2 + 0x14) = uStack_20._2_1_;
      return 0;
    }
  }
  return 0x8b2d;
}



/* ===== FUN_0006f864 @ 0006f864  cfg401-rate-mode ===== */

undefined4 FUN_0006f864(int param_1,int param_2)

{
  int iVar1;
  undefined4 uVar2;
  int iVar3;
  undefined4 uVar4;
  int iVar5;
  int iVar6;
  
  if ((param_1 == 0) || (param_2 == 0)) {
    return 0x8b2d;
  }
  iVar1 = FUN_000e166c(*(undefined1 *)(*(int *)(param_1 + 0x4b8) + 0xd6d));
  if (iVar1 == 0) {
    FUN_00041f90(DAT_0006f950,0x518,*(undefined1 *)(*(int *)(param_1 + 0x4b0) + 1));
    return 0x8b2d;
  }
  if (*(char *)(param_2 + 2) != '\0') {
    *(char *)(param_2 + 10) = *(char *)(iVar1 + 2);
    FUN_00041f90(DAT_0006f954,0x530,*(undefined1 *)(iVar1 + 2));
    return 0;
  }
  if ((*(char *)(iVar1 + 2) != '\0') || (*(char *)(param_2 + 10) != '\x01')) goto LAB_0006f8e8;
  *(undefined1 *)(iVar1 + 2) = 1;
  iVar6 = *(int *)(param_1 + 0x4b8);
  if (iVar6 == 0) {
    uVar4 = 0x718;
    uVar2 = DAT_0006f950;
LAB_0006f8ba:
    FUN_00042c28(uVar2,uVar4);
  }
  else {
    iVar3 = FUN_000e166c(*(undefined1 *)(iVar6 + 0xd6d));
    if (iVar3 == 0) {
      FUN_00041df4(DAT_0006f950,0x721,*(undefined1 *)(iVar6 + 0xd6c),*(undefined1 *)(iVar6 + 0xd6d))
      ;
    }
    else {
      iVar6 = FUN_000e0c00(0,*(undefined1 *)(iVar3 + 1));
      if (iVar6 == 0) {
        uVar4 = 0xab0;
        uVar2 = DAT_0006f958;
        goto LAB_0006f8ba;
      }
      iVar5 = 0;
      do {
        if ((*(ushort *)(iVar6 + iVar5 * 4 + 6) & 0x780) != 0) {
          FUN_0006f43c(iVar5 * 4 + iVar6 + 4,iVar5 * 0x14 + iVar3 + 0x94);
        }
        iVar5 = iVar5 + 1;
      } while (iVar5 != 4);
    }
  }
  FUN_00042c28(DAT_0006f954,0x522);
LAB_0006f8e8:
  if ((*(char *)(iVar1 + 2) == '\x01') && (*(char *)(param_2 + 10) == '\0')) {
    *(undefined1 *)(iVar1 + 2) = 0;
    FUN_00042c28(DAT_0006f954,0x529);
  }
  return 0;
}



/* ===== FUN_0006c4ac @ 0006c4ac  cfg409-ar-dev-param ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0006c4ac(int param_1,int param_2)

{
  char cVar1;
  int iVar2;
  int iVar3;
  undefined4 uVar4;
  int iVar5;
  int iVar6;
  uint uVar7;
  
  iVar3 = FUN_000e166c(*(undefined1 *)(*(int *)(param_1 + 0x4b8) + 0xd6d));
  iVar2 = _DAT_0006c538;
  if (iVar3 == 0) {
    FUN_00041f90(_DAT_0006c534,0x6d9,*(undefined1 *)(*(int *)(param_1 + 0x4b0) + 1));
    uVar4 = 0x8b2d;
  }
  else {
    iVar6 = 0;
    do {
      if (*(char *)(param_2 + 10) == *(char *)(iVar2 + iVar6 * 8)) {
        iVar5 = iVar6 * 8 + iVar2;
        uVar7 = (uint)*(ushort *)(iVar5 + 2);
        cVar1 = *(char *)(iVar5 + 1);
        if (cVar1 == '\x01') {
          if (*(char *)(param_2 + 2) == '\0') {
            *(char *)(iVar3 + uVar7) = (char)*(undefined4 *)(param_2 + 0xb);
          }
          else {
            uVar7 = (uint)*(byte *)(iVar3 + uVar7);
LAB_0006c506:
            *(uint *)(param_2 + 0xb) = uVar7;
          }
        }
        else if (cVar1 == '\x02') {
          if (*(char *)(param_2 + 2) != '\0') {
            uVar7 = (uint)*(ushort *)(iVar3 + uVar7);
            goto LAB_0006c506;
          }
          *(short *)(iVar3 + uVar7) = (short)*(undefined4 *)(param_2 + 0xb);
        }
        else if (cVar1 == '\x03') {
          if (*(char *)(param_2 + 2) != '\0') {
            uVar7 = *(uint *)(iVar3 + uVar7);
            goto LAB_0006c506;
          }
          *(undefined4 *)(iVar3 + uVar7) = *(undefined4 *)(param_2 + 0xb);
        }
      }
      iVar6 = iVar6 + 1;
    } while (iVar6 != 0x1a);
    uVar4 = 0;
  }
  return uVar4;
}



/* ===== FUN_0006bd3c @ 0006bd3c  cfg410-tx-cnt ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0006bd3c(int param_1,int param_2,undefined4 param_3,undefined4 param_4)

{
  char cVar1;
  char cVar2;
  undefined1 uVar3;
  int iVar4;
  undefined4 uVar5;
  
  if (param_1 == 0) {
    return 0x8b2d;
  }
  if (param_2 == 0) {
    return 0x8b2d;
  }
  cVar1 = *(char *)(param_2 + 3);
  uVar3 = *(undefined1 *)(*(int *)(param_1 + 0x4b8) + 0xd70);
  cVar2 = *(char *)(param_2 + 2);
  if (cVar2 != '\0') {
    switch(cVar1) {
    case '\0':
      uVar5 = 0;
      break;
    case '\x01':
    case '\x02':
      uVar5 = 1;
      goto code_r0x0006be28;
    default:
      uVar5 = 0x78e;
      goto LAB_0006bdd8;
    case '\x05':
      uVar5 = 5;
      break;
    case '\x06':
    case '\a':
      uVar5 = 7;
code_r0x0006be28:
      iVar4 = FUN_000e0c00(uVar5,uVar3,param_3,cVar2,param_4);
      if (iVar4 != 0) {
        if (cVar1 != '\f') goto code_r0x0006be04;
code_r0x0006be48:
        *(char *)(param_2 + 10) = (char)((*(ushort *)(iVar4 + 6) & 0x7ff) >> 7);
        goto code_r0x0006bdb0;
      }
      goto code_r0x0006bd76;
    case '\f':
      iVar4 = FUN_000e0c00(0x13,uVar3,param_3,cVar2,param_4);
      if (iVar4 == 0) goto code_r0x0006bd76;
      goto code_r0x0006be48;
    }
    iVar4 = FUN_000e0c00(uVar5,uVar3,param_3,cVar2,param_4);
    if (iVar4 != 0) {
code_r0x0006be04:
      *(char *)(param_2 + 10) = (char)((*(ushort *)(iVar4 + 6) & 0x7ff) >> 7);
      *(char *)(param_2 + 0xb) = (char)((*(ushort *)(iVar4 + 10) & 0x7ff) >> 7);
      *(char *)(param_2 + 0xc) = (char)((*(ushort *)(iVar4 + 0xe) & 0x7ff) >> 7);
      *(char *)(param_2 + 0xd) = (char)((*(ushort *)(iVar4 + 0x12) & 0x7ff) >> 7);
      goto code_r0x0006bdb0;
    }
    goto code_r0x0006bd76;
  }
  switch(cVar1) {
  case '\0':
    uVar5 = 0;
    break;
  case '\x01':
  case '\x02':
    uVar5 = 1;
    goto code_r0x0006bd7c;
  default:
    uVar5 = 0x752;
LAB_0006bdd8:
    FUN_00041f90(_DAT_0006be5c,uVar5,cVar1);
    return 0x8b2d;
  case '\x05':
    uVar5 = 5;
    break;
  case '\x06':
  case '\a':
    uVar5 = 7;
code_r0x0006bd7c:
    iVar4 = FUN_000e0c00(uVar5,uVar3,param_3,0,param_4);
    if (iVar4 != 0) {
      if (cVar1 != '\f') goto code_r0x0006bd88;
code_r0x0006bdc6:
      *(ushort *)(iVar4 + 6) =
           *(ushort *)(iVar4 + 6) & 0xf87f | (*(byte *)(param_2 + 10) & 0xf) << 7;
      goto code_r0x0006bdb0;
    }
    goto code_r0x0006bd76;
  case '\f':
    iVar4 = FUN_000e0c00(0x13,uVar3,param_3,0,param_4);
    if (iVar4 != 0) goto code_r0x0006bdc6;
    goto code_r0x0006bd76;
  }
  iVar4 = FUN_000e0c00(uVar5,uVar3,param_3,0,param_4);
  if (iVar4 == 0) {
code_r0x0006bd76:
    uVar5 = 100;
  }
  else {
code_r0x0006bd88:
    *(ushort *)(iVar4 + 6) = *(ushort *)(iVar4 + 6) & 0xf87f | (*(byte *)(param_2 + 10) & 0xf) << 7;
    *(ushort *)(iVar4 + 10) =
         *(ushort *)(iVar4 + 10) & 0xf87f | (*(byte *)(param_2 + 0xb) & 0xf) << 7;
    *(ushort *)(iVar4 + 0xe) =
         *(ushort *)(iVar4 + 0xe) & 0xf87f | (*(byte *)(param_2 + 0xc) & 0xf) << 7;
    *(ushort *)(iVar4 + 0x12) =
         *(ushort *)(iVar4 + 0x12) & 0xf87f | (*(byte *)(param_2 + 0xd) & 0xf) << 7;
code_r0x0006bdb0:
    uVar5 = 0;
  }
  return uVar5;
}



/* ===== FUN_0006f6d0 @ 0006f6d0  cfg411-hi-rate ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

int FUN_0006f6d0(int param_1,int param_2,undefined4 param_3,undefined4 param_4)

{
  undefined1 uVar1;
  byte bVar2;
  char cVar3;
  uint uVar4;
  undefined4 uVar5;
  int iVar6;
  int iVar7;
  
  if ((param_1 == 0) || (param_2 == 0)) {
    return 0x8b2d;
  }
  cVar3 = *(char *)(param_2 + 3);
  uVar1 = *(undefined1 *)(*(int *)(param_1 + 0x4b8) + 0xd70);
  if (*(char *)(param_2 + 2) != '\0') {
    if (cVar3 == '\0') {
      uVar5 = 0;
    }
    else if (cVar3 == '\t') {
      uVar5 = 0x10;
    }
    else if (cVar3 == '\n') {
      uVar5 = 0xf;
    }
    else {
      uVar5 = 0x13;
    }
    iVar7 = FUN_000e0c00(uVar5,uVar1,cVar3,*(char *)(param_2 + 2),param_4);
    if (iVar7 == 0) {
      return 100;
    }
    iVar7 = iVar7 + (uint)*(byte *)(param_2 + 10) * 4;
    bVar2 = *(byte *)(iVar7 + 5) >> 4;
    *(byte *)(param_2 + 0xb) = bVar2;
    *(byte *)(param_2 + 0xe) = *(byte *)(iVar7 + 4) >> 6;
    if (bVar2 < 0xc) {
      if ((1 << bVar2 & 0xd10U) != 0) {
        *(byte *)(param_2 + 0xd) = *(byte *)(iVar7 + 6) & 0xf;
        *(char *)(param_2 + 0xc) = (char)((*(byte *)(iVar7 + 6) & 0x3f) >> 4) + '\x01';
        return 0;
      }
      if ((1 << bVar2 & 0xcU) != 0) {
        *(byte *)(param_2 + 0xd) = *(byte *)(iVar7 + 6) & 0x3f;
        cVar3 = FUN_000e0aac();
        *(char *)(param_2 + 0xc) = cVar3 + '\x01';
        return 0;
      }
    }
    FUN_00041f90(_DAT_0006f860,0x834);
    return 0x8b2d;
  }
  switch(cVar3) {
  case '\0':
    uVar5 = 0;
    break;
  default:
    FUN_00041f90(_DAT_0006f860,0x7e2);
    iVar7 = 0x792a;
    goto code_r0x0006f76c;
  case '\t':
    uVar5 = 0x10;
    break;
  case '\n':
    uVar5 = 0xf;
    break;
  case '\f':
    uVar5 = 0x13;
  }
  iVar7 = FUN_000e0c00(uVar5,uVar1,cVar3,0,param_4);
  if (iVar7 == 0) {
    iVar7 = 100;
    goto code_r0x0006f76c;
  }
  iVar6 = iVar7 + (uint)*(byte *)(param_2 + 10) * 4;
  *(byte *)(iVar6 + 5) = *(byte *)(iVar6 + 5) & 0xf | *(char *)(param_2 + 0xb) << 4;
  iVar6 = iVar7 + (uint)*(byte *)(param_2 + 10) * 4;
  *(byte *)(iVar6 + 4) = *(byte *)(iVar6 + 4) & 0x3f | *(char *)(param_2 + 0xe) << 6;
  if (*(byte *)(param_2 + 0xb) < 0xc) {
    uVar4 = 1 << (uint)*(byte *)(param_2 + 0xb);
    if ((uVar4 & 0xd10) != 0) {
      iVar7 = iVar7 + (uint)*(byte *)(param_2 + 10) * 4;
      *(byte *)(iVar7 + 6) =
           *(byte *)(iVar7 + 6) & 0xc0 |
           (*(byte *)(param_2 + 0xd) | *(char *)(param_2 + 0xc) << 4) & 0x3f;
      iVar7 = 0;
      goto code_r0x0006f76c;
    }
    if ((uVar4 & 0xc) != 0) {
      iVar7 = iVar7 + (uint)*(byte *)(param_2 + 10) * 4;
      *(byte *)(iVar7 + 6) = *(byte *)(iVar7 + 6) & 0xc0 | *(byte *)(param_2 + 0xd) & 0x3f;
      iVar7 = 0;
      goto code_r0x0006f76c;
    }
  }
  FUN_00041f90(_DAT_0006f860,0x7ff);
  iVar7 = 0x8b2d;
code_r0x0006f76c:
  uVar4 = FUN_000e2348(*(undefined1 *)(*(int *)(param_1 + 0x4b0) + 1));
  if (1 < uVar4) {
    FUN_00041f90(_DAT_0006f860,0x87d,*(undefined1 *)(*(int *)(param_1 + 0x4b0) + 1));
  }
  if (((iVar7 == 0) && (*(char *)(param_2 + 3) == '\0')) && (uVar4 == 1)) {
    func_0x0006f524(*(undefined4 *)(param_1 + 0x4b8),*(undefined1 *)(param_2 + 10));
  }
  return iVar7;
}



/* ===== FUN_0006f588 @ 0006f588  cfg416-legacy-rate ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

uint FUN_0006f588(int param_1,int param_2,undefined4 param_3,undefined4 param_4)

{
  byte bVar1;
  byte bVar2;
  char cVar3;
  uint uVar4;
  byte *pbVar5;
  int iVar6;
  uint uVar7;
  
  if ((param_1 == 0) || (param_2 == 0)) {
    return 0x8b2d;
  }
  uVar7 = (uint)*(byte *)(param_2 + 3);
  iVar6 = *(int *)(param_1 + 0x4b8);
  cVar3 = *(char *)(_DAT_0006f6c8 + uVar7);
  if (*(char *)(param_2 + 2) != '\0') {
    if (uVar7 == 0xc) {
      cVar3 = '\x13';
    }
    else if (cVar3 == '\x19') {
      FUN_00041f90(_DAT_0006f6cc,0xa9a,uVar7);
      return 0x792a;
    }
    pbVar5 = (byte *)FUN_000e0c00(cVar3,*(undefined1 *)(iVar6 + 0xd70),*(char *)(param_2 + 2),iVar6,
                                  param_4);
    if (pbVar5 == (byte *)0x0) {
      return 100;
    }
    bVar1 = *(byte *)(param_2 + 10);
    *(byte *)(param_2 + 0xc) = pbVar5[(uint)bVar1 * 4 + 5] >> 4;
    *(byte *)(param_2 + 0xb) = pbVar5[(uint)bVar1 * 4 + 6] & 0x3f;
    bVar2 = *pbVar5;
    if ((bVar2 & 0x40) == 0) {
      *(undefined1 *)(param_2 + 0xd) = 3;
      return bVar2 & 0x40;
    }
    if (uVar7 == 8) {
      *(char *)(param_2 + 0xd) = (char)((*(ushort *)(pbVar5 + (uint)bVar1 * 4 + 6) & 0x7ff) >> 7);
      return 0;
    }
    return 0;
  }
  if (uVar7 == 0xc) {
    cVar3 = '\x13';
  }
  else if (cVar3 == '\x19') {
    FUN_00041f90(_DAT_0006f6cc,0xa76,uVar7);
    uVar7 = 0x792a;
    goto LAB_0006f5c2;
  }
  pbVar5 = (byte *)FUN_000e0c00(cVar3,*(undefined1 *)(iVar6 + 0xd70),0,iVar6,param_4);
  if (pbVar5 == (byte *)0x0) {
    uVar7 = 100;
  }
  else {
    pbVar5[(uint)*(byte *)(param_2 + 10) * 4 + 6] =
         pbVar5[(uint)*(byte *)(param_2 + 10) * 4 + 6] & 0xc0 | *(byte *)(param_2 + 0xb) & 0x3f;
    pbVar5[(uint)*(byte *)(param_2 + 10) * 4 + 5] =
         pbVar5[(uint)*(byte *)(param_2 + 10) * 4 + 5] & 0xf | *(char *)(param_2 + 0xc) << 4;
    pbVar5[(uint)*(byte *)(param_2 + 10) * 4 + 4] =
         pbVar5[(uint)*(byte *)(param_2 + 10) * 4 + 4] & 0x3f;
    if (uVar7 == 8) {
      *(ushort *)(pbVar5 + (uint)*(byte *)(param_2 + 10) * 4 + 6) =
           *(ushort *)(pbVar5 + (uint)*(byte *)(param_2 + 10) * 4 + 6) & 0xf87f |
           (*(byte *)(param_2 + 0xd) & 0xf) << 7;
    }
    uVar7 = 0;
    *pbVar5 = *pbVar5 | 0x40;
  }
LAB_0006f5c2:
  uVar4 = FUN_000e2348(*(undefined1 *)(*(int *)(param_1 + 0x4b8) + 0xd6d));
  if (1 < uVar4) {
    FUN_00041df4(_DAT_0006f6cc,0xad3,*(undefined1 *)(*(int *)(param_1 + 0x4b8) + 0xd6c),
                 *(undefined1 *)(*(int *)(param_1 + 0x4b8) + 0xd6d));
  }
  if (uVar7 != 0) {
    return uVar7;
  }
  if ((*(char *)(param_2 + 3) == '\0') && (uVar4 == 1)) {
    func_0x0006f524(*(undefined4 *)(param_1 + 0x4b8),*(undefined1 *)(param_2 + 10));
    return 0;
  }
  return 0;
}



/* ===== FUN_0006be60 @ 0006be60  cfg407-freq-bw-mode ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0006be60(int param_1,int param_2)

{
  char cVar1;
  int iVar2;
  undefined4 uVar3;
  uint uVar4;
  
  if (param_1 == 0) {
    return 0x8b2d;
  }
  if (param_2 == 0) {
    return 0x8b2d;
  }
  uVar4 = (uint)*(byte *)(param_2 + 3);
  cVar1 = *(char *)(_DAT_0006bef0 + uVar4);
  if (*(char *)(param_2 + 2) != '\0') {
    if (uVar4 == 0xc) {
      cVar1 = '\r';
    }
    else if (cVar1 == '\x19') {
      uVar3 = 0x1c9;
      goto LAB_0006be86;
    }
    iVar2 = FUN_000e0c00(cVar1);
    if (iVar2 == 0) {
      return 100;
    }
    iVar2 = iVar2 + (uint)*(byte *)(param_2 + 10) * 4;
    *(byte *)(param_2 + 0xc) = *(byte *)(iVar2 + 5) >> 4;
    *(char *)(param_2 + 0xb) = (char)((*(byte *)(iVar2 + 4) & 0x3f) >> 3);
    return 0;
  }
  if (uVar4 == 0xc) {
    cVar1 = '\r';
  }
  else if (cVar1 == '\x19') {
    uVar3 = 0x1a4;
    goto LAB_0006be86;
  }
  if ((*(char *)(*(int *)(param_1 + 0x4b8) + 0xd70) != '\0') || (*(byte *)(param_2 + 0xb) < 2)) {
    iVar2 = FUN_000e0c00(cVar1);
    if (iVar2 == 0) {
      return 100;
    }
    iVar2 = iVar2 + (uint)*(byte *)(param_2 + 10) * 4;
    *(byte *)(iVar2 + 4) = *(byte *)(iVar2 + 4) & 199 | (*(byte *)(param_2 + 0xb) & 7) << 3;
    return 0;
  }
  uVar3 = 0x1aa;
LAB_0006be86:
  FUN_00041f90(_DAT_0006bef4,uVar3);
  return 0x8b2d;
}



/* ===== FUN_0006c048 @ 0006c048  cfg402-fec-coding ===== */

undefined4 FUN_0006c048(int param_1,int param_2,undefined4 param_3,undefined4 param_4)

{
  char cVar1;
  undefined1 uVar2;
  undefined1 uVar3;
  int iVar4;
  undefined4 uVar5;
  
  if ((param_1 == 0) || (param_2 == 0)) {
    return 0x8b2d;
  }
  cVar1 = *(char *)(param_2 + 3);
  uVar2 = *(undefined1 *)(*(int *)(param_1 + 0x4b8) + 0xd70);
  if (*(char *)(param_2 + 2) == '\0') {
    if (cVar1 == '\n') {
      uVar3 = 0xf;
    }
    else if (cVar1 == '\f') {
      uVar3 = 0x13;
    }
    else {
      if (cVar1 != '\0') {
        FUN_00041f90(DAT_0006c0e4,0x96,cVar1);
        return 0x792a;
      }
      uVar3 = 0;
    }
    iVar4 = FUN_000e0c00(uVar3,uVar2,param_3,0,param_4);
    if (iVar4 != 0) {
      *(byte *)(iVar4 + 5) = *(byte *)(iVar4 + 5) & 0xf7 | (*(byte *)(param_2 + 10) & 1) << 3;
      if (cVar1 == '\0') {
        *(byte *)(iVar4 + 9) = *(byte *)(iVar4 + 9) & 0xf7 | (*(byte *)(param_2 + 10) & 1) << 3;
        *(byte *)(iVar4 + 0xd) = *(byte *)(iVar4 + 0xd) & 0xf7 | (*(byte *)(param_2 + 10) & 1) << 3;
        *(byte *)(iVar4 + 0x11) =
             *(byte *)(iVar4 + 0x11) & 0xf7 | (*(byte *)(param_2 + 10) & 1) << 3;
      }
      return 0;
    }
  }
  else {
    if (cVar1 == '\0') {
      uVar5 = 0;
    }
    else {
      uVar5 = 0xf;
    }
    iVar4 = FUN_000e0c00(uVar5,uVar2,param_3,*(char *)(param_2 + 2),param_4);
    if (iVar4 != 0) {
      *(char *)(param_2 + 10) = (char)((*(byte *)(iVar4 + 5) & 0xf) >> 3);
      return 0;
    }
  }
  return 100;
}



/* ===== FUN_0006c28c @ 0006c28c  cfg413-mu-tx-cnt ===== */

undefined4 FUN_0006c28c(int param_1,int param_2)

{
  undefined1 uVar1;
  int iVar2;
  
  if ((param_1 == 0) || (param_2 == 0)) {
    return 0x8b2d;
  }
  uVar1 = *(undefined1 *)(*(int *)(param_1 + 0x4b8) + 0xd70);
  if (*(char *)(param_2 + 2) == '\0') {
    if (*(char *)(param_2 + 3) == '\x03') {
      iVar2 = FUN_0009e66c();
    }
    else {
      iVar2 = FUN_0009eafc(uVar1);
    }
    if (iVar2 != 0) {
      *(byte *)(iVar2 + 1) = *(byte *)(iVar2 + 1) & 0xc3 | (*(byte *)(param_2 + 10) & 0xf) << 2;
      return 0;
    }
  }
  else {
    if (*(char *)(param_2 + 3) == '\x03') {
      iVar2 = FUN_0009e66c();
    }
    else {
      iVar2 = FUN_0009eafc(uVar1);
    }
    if (iVar2 != 0) {
      *(char *)(param_2 + 10) = (char)((*(byte *)(iVar2 + 1) & 0x3f) >> 2);
      return 0;
    }
  }
  return 100;
}



