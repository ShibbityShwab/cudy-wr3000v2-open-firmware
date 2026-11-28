/* Host KAT shim: module parameter registration is a no-op off-kernel.
 * module_param_named() appears at file scope in the builder sources, so it
 * must expand to a declaration (a harmless extern stub variable); the
 * description macro expands to nothing.  Lane wifi-two-cycle. */
#ifndef HOST_SHIM_LINUX_MODULEPARAM_H
#define HOST_SHIM_LINUX_MODULEPARAM_H
#define module_param_named(name, var, type, perm) extern int host_stub_##name
#define MODULE_PARM_DESC(name, desc)
#endif
