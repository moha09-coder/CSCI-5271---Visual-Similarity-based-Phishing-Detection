"""Render figures from the recorded experiment summaries (no model inference)."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parent / 'figures'
OUT.mkdir(exist_ok=True)
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.titleweight':'bold','figure.dpi':150,'savefig.dpi':240,'svg.fonttype':'none'})
N=2687
names=['RGB','Grayscale','HOG','HSV']

def base(title, subtitle, ylabel, size=(8.4,4.8)):
    fig, ax=plt.subplots(figsize=size)
    fig.suptitle(title,x=.12,y=.97,ha='left',fontsize=17,fontweight='bold')
    fig.text(.12,.895,subtitle,fontsize=10,ha='left')
    ax.set_ylabel(ylabel)
    ax.grid(axis='y',alpha=.22)
    ax.set_axisbelow(True)
    return fig,ax

def save(fig,name,note):
    fig.text(.12,.025,note,fontsize=9,ha='left',wrap=True)
    fig.subplots_adjust(top=.80,bottom=.17,left=.12,right=.96)
    for ext in ('png','svg'):
        fig.savefig(OUT/f'{name}.{ext}',bbox_inches='tight',pad_inches=.18)
    plt.close(fig)

def bars(ax,labels,values,fmt,ylim):
    b=ax.bar(labels,values,width=.58)
    ax.bar_label(b,labels=[fmt.format(v) for v in values],padding=4,fontsize=11)
    ax.set_ylim(*ylim)

fig,ax=base('01  Controlled Chase logo comparison','Single reference • RGB Involution cosine similarity','Similarity')
bars(ax,['Original','Shape','Text','Font','Color (red)'],[1,.9204768,.70708156,.6777076,.6134223],'{:.3f}',(0,1.15))
ax.axhline(.7,linestyle='--',label='Original matching threshold: 0.7');ax.legend(loc='lower left',frameon=False)
save(fig,'01_chase_controlled_similarity','Controlled cropped logo comparisons, not website detection outcomes.')

fig,ax=base('02  Chase color experiment','Four recolored variants • same original reference','Similarity')
x=np.arange(4);rgb=[.613422,.705122,.613411,.744177];gray=[.865964,.864169,.865889,.832620];hog=[.751650,.752039,.751432,.750668];hsv=[.00014]*4
for i,(label,values) in enumerate(zip(names,[rgb,gray,hog,hsv])):
    ax.bar(x+(i-1.5)*.19,values,.19,label=label)
ax.set_xticks(x,['Red','Green','Purple','Black']);ax.set_ylim(0,1.12);ax.legend(ncol=4,loc='upper center',frameon=False)
save(fig,'02_chase_component_similarity','RGB threshold does not transfer to the other representations. HSV ≈ 0.00014 for each variant.')

fig,ax=base('03  Component identification accuracy','2,687 queries • 275 tested brands • 277 candidate brands','Top-1 accuracy (%)')
bars(ax,names,[66.207667,65.091180,13.583923,11.871976],'{:.2f}%',(0,80))
save(fig,'03_component_accuracy','Closed-set logo matching with one reference per candidate brand.')

fig,ax=base('04  RGB versus grayscale similarity','Paired correct-brand similarities across 2,687 test logos','Number of logos')
bars(ax,['Grayscale higher','RGB higher','Approximately equal'],[1739,906,42],'{:,.0f}',(0,2100))
save(fig,'04_rgb_grayscale_comparison','Mean correct-brand similarity: RGB 0.5714; grayscale 0.5860. Higher similarity is not necessarily correct ranking.')

fig,ax=base('05  Exclusive correct predictions','Correctly identified by one representation and missed by the other three','Number of logos')
bars(ax,names,[95,72,13,44],'{:.0f}',(0,115))
save(fig,'05_exclusive_component_contribution','Full cohort overlap analysis: 2,687 queries. Exclusive successes do not guarantee fusion gains.')

fig,ax=base('06  Cumulative component coverage','Oracle selection: a query counts if any included component ranks its true brand first','Coverage (%)')
vals=np.array([1779,1862,1875,1919]);b=ax.bar(['RGB','+ Grayscale','+ HOG','+ HSV'],vals/N*100,width=.58)
ax.bar_label(b,labels=[f'{v/N*100:.2f}%\n({v:,})' for v in vals],padding=4);ax.set_ylim(0,85)
save(fig,'06_oracle_coverage','140 additional correct cases vs RGB. Oracle coverage is not achieved fusion accuracy or a bound on score fusion.')

fig,ax=base('07  Learned fusion weights','Nonnegative conditional multinomial logistic regression • selected L2 = 0.001','Normalized weight (%)')
weights=np.array([.5258768840933827,.3776660391987368,0,.09645707670788045])*100
bars(ax,names,weights,'{:.2f}%',(0,65))
save(fig,'07_learned_weights','Weights learned on 165 query brands and regularization selected on 55 separate validation brands.')

fig,ax=base('08  Held-out fusion evaluation','527 test queries • 55 query brands excluded from weight training','Top-1 accuracy (%)',size=(9.5,5))
labels=['RGB','Grayscale','HOG','HSV','Equal fusion','Learned fusion'];x=np.arange(6)
a=[64.136622,61.480076,12.144213,13.092979,47.248577,64.326376];m=[67.608258,64.524465,13.082571,16.047049,53.042596,69.387537]
b1=ax.bar(x-.19,a,.38,label='Query averaged');b2=ax.bar(x+.19,m,.38,label='Brand averaged');ax.bar_label(b1,fmt='%.1f',padding=3,fontsize=9);ax.bar_label(b2,fmt='%.1f',padding=3,fontsize=9)
ax.set_xticks(x,labels);ax.set_ylim(0,88);ax.legend(loc='upper center',ncol=2,frameon=False)
save(fig,'08_heldout_fusion_accuracy','Learned vs RGB: +0.19 percentage points query averaged (one net correct case), +1.78 points brand averaged.')

fig,ax=base('09  Original threshold outcomes','RGB Involution • cutoff 0.7 • full cohort','Number of logos')
bars(ax,['Correct & accepted','Wrong & accepted','Rejected'],[792,19,1876],'{:,.0f}',(0,2250))
save(fig,'09_rgb_threshold_outcomes','Closed-set logo matching outcomes, not website phishing detection or false positive rates.')
print(f'Created 9 PNG and 9 SVG figures in {OUT}')
