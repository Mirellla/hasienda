"""python sheets.py OUT [К1 К3 ...]"""
import sys

import details
import plans

ALL = dict(K1=plans.k1, K2=details.k2, K3=plans.k3, K4=plans.k4, K5=plans.k5, K6=details.k6, K7=plans.k7, K8=details.k8, K9=details.k9)
if __name__ == '__main__':
    for k in sys.argv[2:] or ALL: ALL[k](sys.argv[1])
