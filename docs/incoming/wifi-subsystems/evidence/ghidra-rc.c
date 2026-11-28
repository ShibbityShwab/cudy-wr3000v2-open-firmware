/* ===== FUN_0006b990 @ 0006b990  alg-range-400-427-rate-control ===== */

undefined4 FUN_0006b990(int param_1,short *param_2)

{
  undefined4 uVar1;
  int iVar2;
  
  if ((param_1 == 0) || (param_2 == (short *)0x0)) {
    uVar1 = 0xba8;
  }
  else {
    if (*(int *)(param_1 + 0x4b8) != 0) {
      iVar2 = 0;
      do {
        if (*(short *)(iVar2 + DAT_0006b9e4) == *param_2) {
          uVar1 = (**(code **)(DAT_0006b9e4 + iVar2 + 4))(param_1,param_2);
          *(undefined4 *)(param_2 + 2) = uVar1;
          return uVar1;
        }
        iVar2 = iVar2 + 8;
      } while (iVar2 != 0xb0);
      FUN_00041f90(DAT_0006b9e0,0xbbc);
      return 0x8b2d;
    }
    uVar1 = 0xbae;
  }
  FUN_00042c28(DAT_0006b9e0,uVar1);
  return 100;
}



/* ===== FUN_00057e1c @ 00057e1c  alg-range-1800-1814-tpc ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_00057e1c(int param_1,short *param_2)

{
  undefined4 uVar1;
  int iVar2;
  
  if ((param_1 == 0) || (param_2 == (short *)0x0)) {
    FUN_00042c28(_DAT_00057e60,0x2ba);
    uVar1 = 100;
  }
  else {
    iVar2 = 0;
    do {
      if (*(short *)(_DAT_00057e64 + iVar2 * 8) == *param_2) {
                    /* WARNING: Could not recover jumptable at 0x00057e48. Too many branches */
                    /* WARNING: Treating indirect jump as call */
        uVar1 = (**(code **)(_DAT_00057e64 + iVar2 * 8 + 4))();
        return uVar1;
      }
      iVar2 = iVar2 + 1;
    } while (iVar2 != 9);
    FUN_00041f90(_DAT_00057e60,0x2c6);
    uVar1 = 0;
  }
  return uVar1;
}



/* ===== FUN_0007243c @ 0007243c  alg-range-3500-3529-eqment ===== */

/* WARNING: Globals starting with '_' overlap smaller symbols at the same address */

undefined4 FUN_0007243c(int param_1,ushort *param_2,undefined4 param_3)

{
  undefined4 uVar1;
  uint uVar2;
  uint uVar3;
  uint uVar4;
  code *UNRECOVERED_JUMPTABLE;
  
  if ((param_1 == 0) || (param_2 == (ushort *)0x0)) {
    FUN_00041df4(_DAT_000724c0,0x4fc,param_1,param_2,param_1,param_2,param_3);
    uVar1 = 100;
  }
  else {
    FUN_00041df4(_DAT_000724c4,0x501,*param_2,0xdad,param_1,param_2,param_3);
    uVar3 = (uint)*param_2;
    if (uVar3 - 0xdad < 0x1d) {
      uVar4 = 0;
      do {
        uVar2 = uVar4 & 0xff;
        if (uVar3 == *(uint *)(_DAT_000724c8 + uVar4 * 8)) goto LAB_000724a6;
        uVar4 = uVar4 + 1;
      } while (uVar4 != 0x18);
      uVar2 = 0x18;
LAB_000724a6:
      UNRECOVERED_JUMPTABLE = *(code **)(_DAT_000724c8 + uVar2 * 8 + 4);
      if (UNRECOVERED_JUMPTABLE != (code *)0x0) {
                    /* WARNING: Could not recover jumptable at 0x000724b8. Too many branches */
                    /* WARNING: Treating indirect jump as call */
        uVar1 = (*UNRECOVERED_JUMPTABLE)(param_1,param_2);
        return uVar1;
      }
      uVar1 = 0;
    }
    else {
      FUN_00041cde(_DAT_000724c0,0x50e,uVar3,0xdac,0xdca);
      uVar1 = 0x8b2d;
    }
  }
  return uVar1;
}



