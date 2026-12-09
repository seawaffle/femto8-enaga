pico-8 cartridge // http://www.pico-8.com
version 41
__lua__
-- drawing test for the enaga port: fixed scenes, the next on each press of o, to compare the fast
-- drawing paths against femto8's own loops (tools/test_draw.py). nothing random, nothing timed.
n=1
function _init()
 for i=0,63 do
  for y=0,7 do for x=0,7 do
   sset((i%16)*8+x,flr(i/16)*8+y,(x+y*3+i)%16)
  end end
 end
 for y=0,31 do for x=0,63 do mset(x,y,(x*7+y*3)%64) end end
end
function _update() if btnp(4) and n<#scenes then n+=1 end end
function sprites(flipx,flipy)
 for i=0,15 do
  spr(i,-6+i*9,-5+i*9,1,1,flipx,flipy)
  spr(16+i,120-i*9,-3+i*9,2,2,flipy,flipx)
 end
end
scenes={
 function() cls(1) sprites(false,false) end,
 function() cls(2) sprites(true,false) end,
 function() cls(3) sprites(false,true) end,
 function() cls() camera(-20,13) sprites(true,true) camera() end,
 function() cls(5) clip(10,20,90,70) sprites(false,false) rectfill(-500,-500,500,500,9) sprites(true,false) clip() end,
 function() cls() palt(0,false) palt(3,true) pal(5,12) pal(7,8) sprites(false,false) pal() palt() end,
 function() cls(1) map(0,0,0,0,16,16) end,
 function() cls(1) camera(37,21) map(0,0,-8,-8,32,32) camera() end,
 function() cls() for i=0,15 do rectfill(i*8-3,i*5-7,i*8+9,i*5+30,i) end rectfill(100,100,90,90,7) rectfill(126,0,300,3,8) rectfill(-9,125,1,400,9) end,
 function() cls(6) clip(3,5,101,97) camera(-7,9) for i=0,15 do rectfill(i*9-20,i*7-20,i*9+11,i*7+3,i) end camera() clip() end,
 function() cls() for i=0,20 do print("hello enaga "..i,-10+i*3,-4+i*7,i%16) end end,
 function() cls(2) camera(5,-9) clip(8,8,100,100) for i=0,20 do print("\129\130 abcdefghijklmnopq "..i,-10+i*3,-4+i*7,i%16) end clip() camera() end,
 function() cls() for i=0,9 do circfill(10+i*12,20+i*9,3+i*2,i+1) circ(118-i*12,20+i*9,3+i*2,i+5) end line(-10,-10,140,90,7) line(0,127,127,0,8) end,
 function() cls() ovalfill(5,5,120,60,3) oval(10,70,117,125,9) rect(-5,-5,60,60,12) rectfill(40,40,-20,150,14) end,
 function() cls() fillp(0b0011001111001100) rectfill(0,0,127,127,0x1c) circfill(64,64,40,0x8a) fillp() rectfill(50,50,77,77,7) end,
 function() cls() fillp(0b1010010110100101.1) rectfill(-10,-10,90,90,3) sprites(false,false) print("fillp on",40,100,7) fillp() end,
 function() cls(1) poke(0x5f5e,0b11110011) rectfill(0,0,90,90,15) sprites(false,false) print("rw mask",40,100,7) poke(0x5f5e,255) end,
 function() cls() sspr(0,0,32,32,-10,-10,100,100) sspr(8,8,16,16,60,70,60,40,true,true) end,
 function() cls() color(11) rectfill(5,5,60,60) print("pen colour",8,70) pset(100,100) pset(100,102,8) line(70,5,120,60) end,
 function() cls(1) camera(9,-7) clip(12,6,95,101) for i=0,15 do line(-20,i*9,150,130-i*8,i) line(i*9,-30,140-i*7,160,i+3) line(i*8,100,i*8,20,i) line(120,i*8,10,i*8,i+5) end line(50,50,50,50,7) clip() camera() end,
 function() cls(3) camera(-5,4) clip(7,9,110,104) palt(0,false) palt(5,true) pal(6,9) sspr(0,0,64,32,-20,-12,29,13) sspr(3,1,41,23,20,10,97,67,true,false) sspr(100,20,50,20,-10,70,130,45,false,true) sspr(5,5,7,9,90,90,40,3) sspr(0,0,16,16,60,60,-20,30) pal() palt() clip() camera() end,
 function() cls(5) camera(3,-2) clip(4,4,118,110) for i=0,9 do print("\^i inverted "..i,-8+i*5,i*6,i+6) print("\#"..i.." on a ground \^#solid",30-i*5,62+i*6,15-i) end clip() camera() end,
 function() cls(2) print("\^wwide \^ttall",2,2,7) print("\^pstripes",2,20,10) print("\^o8ffoutline",2,40,7) print("\^o!5aonly",60,40,12) print("\^x8\^y9spaced out",2,55,11) pal(7,9) print("\^i\#3both",2,80,7) pal() fillp(0x5a5a) print("\#1fill",60,80,7) line(0,90,127,120,0x1c) line(0,125,127,125,0x8a) fillp() end,
 function() cls(4) camera(-300,-300) sprites(false,false) rectfill(0,0,50,50,7) print("off",0,0,7) camera() print("far camera",40,60,7) end,
}
function _draw()
 scenes[n]()
 camera() clip() fillp() pal() palt()
 print(n,120,120,7)
end
