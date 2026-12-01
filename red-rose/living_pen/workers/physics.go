// Fixed 5-second particle and cape dynamics, stdlib only.
// JSON output, no input files, network, or third-party modules.
package main

import (
    "encoding/json"
    "math"
    "os"
)

const fps = 24
const frames = 120
const count = 48
type particle struct {
    X float64 `json:"x"`
    Y float64 `json:"y"`
    Z float64 `json:"z"`
    Radius float64 `json:"radius"`
}
type frame struct {
    Frame int `json:"frame"`
    Cape float64 `json:"cape"`
    Light float64 `json:"light"`
    Particles []particle `json:"particles"`
}
type result struct {
    FPS int `json:"fps"`
    Frames []frame `json:"frames"`
}
func smooth(x float64) float64 {
    x=math.Max(0,math.Min(1,x))
    return x*x*(3-2*x)
}
func main(){
    rows:=make([]frame,frames)
    cape,vel:=0.0,0.0
    dt:=1.0/float64(fps)
    for i:=0;i<frames;i++ {
        t:=float64(i)*dt
        breath:=smooth((t-.35)/.28)*(1-smooth((t-1.65)/.45))
        attack:=smooth((t-1.4)/1.15)
        strike:=smooth((t-2.65)/.32)
        recover:=smooth((t-3.2)/1.1)
        // semi-implicit Euler spring, damping; motion target responds to attack
        target:=-.32*math.Sin(math.Pi*attack)+.12*strike*(1-recover)
        for k:=0;k<4;k++ {
            h:=dt/4
            vel+=(64*(target-cape)-13*vel)*h
            cape+=vel*h
        }
        row:=frame{Frame:i,Cape:cape,Light:1600*breath+500*strike*(1-recover),Particles:make([]particle,count)}
        for j:=0;j<count;j++ {
            // Stable IDs. Age is a periodic emission clock, ballistic trajectory
            // with gravity, widening lateral velocity and fading radius.
            age:=math.Mod(t+float64(j)/float64(count)*.72,.72)
            phase:=age/.72
            angle:=float64(j)*2.399963229728653
            strength:=breath
            if j>=36 {strength=strike*(1-recover)}
            row.Particles[j]=particle{
                X:-.1-3.6*age,
                Y:.70*math.Cos(angle)*age,
                Z:2.4+(.35+.45*math.Sin(angle))*age-1.25*age*age,
                Radius:strength*(.035+.06*(1-phase)),
            }
        }
        rows[i]=row
    }
    if err:=json.NewEncoder(os.Stdout).Encode(result{FPS:fps,Frames:rows});err!=nil {panic(err)}
}
