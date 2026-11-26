#ifndef CO_H
#define CO_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
typedef struct co_context { uint32_t reg[13]; } co_context;   /* a10-a15, b10-b15, b3 */
void co_switch(co_context *from, co_context *to);
#ifdef __cplusplus
}
#endif
#endif
