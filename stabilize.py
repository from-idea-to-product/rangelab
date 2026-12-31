"""Register an image to the first frame and rank possible stationary balls.
Inputs are camera pixels. The tracker never receives simulator motion."""
import numpy as np
import cv2
cv2.setNumThreads(1)
IDENTITY=np.eye(2,3,dtype='float32')

class Register:
    def __init__(self):
        self.first=None
    def update(self,bgr):
        grey=cv2.cvtColor(bgr,cv2.COLOR_BGR2GRAY)
        if self.first is None:
            self.first=grey
            self.points=cv2.goodFeaturesToTrack(grey,maxCorners=185,qualityLevel=.012,
                       minDistance=15,blockSize=5)
            return IDENTITY.copy(),0
        if self.points is None:return IDENTITY.copy(),0
        v,status,err=cv2.calcOpticalFlowPyrLK(self.first,grey,self.points,None,
                  winSize=(17,17),maxLevel=1,criteria=(cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,9,.025))
        ok=(status[:,0]!=0)&(err[:,0]<15)
        a=self.points[ok,0];b=v[ok,0]
        if len(a)<9:return IDENTITY.copy(),0
        matrix,mask=cv2.estimateAffinePartial2D(a,b,method=cv2.RANSAC,ransacReprojThreshold=1.1,
                         maxIters=100,confidence=.99,refineIters=5)
        if matrix is None or mask.sum()<9:return IDENTITY.copy(),0
        # Prevent a stationary scene from being blurred by tiny fitted changes.
        delta=a@matrix[:,:2].T+matrix[:,2]-a
        if np.median(np.linalg.norm(delta,axis=1))<.115:matrix=IDENTITY.copy()
        return np.float32(matrix),int(mask.sum())

def warp(bgr,M,center=None,side=125):
    # M maps coordinates of the fixed reference into current source pixels.
    if center is None:
        h,w=bgr.shape[:2]
    else:
        M=M.copy()
        M[:,2]+=M[:,:2]@(np.float32(center)-side//2)
        h=w=side
    return cv2.warpAffine(bgr,M,(w,h),flags=cv2.WARP_INVERSE_MAP|cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REPLICATE)

def votes(bgr):
    """Votes from compact objects with local contrast. Reject large areas, e.g. shoes."""
    y=cv2.transform(bgr,np.array([[0,.60,.40]],np.float32))
    h,w=y.shape
    v=np.zeros((h,w),np.float32)
    yy=int(.50*h)
    roi=y[yy:]
    local=cv2.morphologyEx(roi,cv2.MORPH_TOPHAT,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(13,13)))
    _,_,boxes,centers=cv2.connectedComponentsWithStats(np.uint8((local>50)&(roi>145)))
    for (left,top,width,height,n),(x,z) in zip(boxes[1:],centers[1:]):
        if 5<=n<=85 and max(width,height)<=13 and min(width,height)>=2:
            v[int(round(z))+yy,int(round(x))]=min(n,25)/25
    return v

def peaks(votes_sum,count):
    """Return interest points, sorted by repeatability and visibility, without a tap."""
    h,w=votes_sum.shape
    y,x=np.mgrid[:h,:w]
    c=cv2.GaussianBlur(votes_sum,(9,9),1.5)*14/max(1,count)
    score=c*(np.exp(-((x-w/2)/(.35*w))**2))*(y/h)**2
    pts=[]
    for _ in range(20):
        z,p=np.unravel_index(score.argmax(),score.shape)
        if score[z,p]<.003:break
        pts.append([int(p),int(z),float(score[z,p])])
        cv2.circle(score,(int(p),int(z)),13,0,-1)
    return pts
